import os
import sys

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import json
import time
import pandas as pd
from database.db_manager import DatabaseManager
from etl.cleaner import DataCleaner
from etl.skill_extractor import SkillExtractor, TAXONOMY_PATH

class PipelineLoader:
    """
    Executes the complete ETL load into the database with idempotency checks.
    Populates lookup tables (companies, roles, skills), postings, and the job_skills bridge.
    Supports genuine real-time live APIs and Kaggle real datasets.
    """
    def __init__(self, db_manager: DatabaseManager = None, raw_csv_path: str = "data/raw/real_job_market_raw.csv"):
        self.db = db_manager or DatabaseManager()
        self.cleaner = DataCleaner(raw_csv_path=raw_csv_path)
        self.extractor = SkillExtractor()

    def load_taxonomy_skills(self):
        """Loads canonical skills and free resource metadata into the skills table."""
        with open(TAXONOMY_PATH, "r", encoding="utf-8") as f:
            tax = json.load(f)
            
        skills_records = []
        for s in tax.get("skills", []):
            skills_records.append((
                s["skill_id"],
                s["canonical_name"],
                s.get("category", "General"),
                s.get("difficulty", "Beginner"),
                s.get("est_hours", 20),
                json.dumps(s.get("free_resources", []))
            ))
            
        if self.db.use_neon:
            from database.sync_verified_realtime_to_neon import batch_run_neon
            batch_run_neon(
                self.db,
                "INSERT INTO skills (skill_id, canonical_name, category, difficulty, est_hours, free_resources_json)",
                skills_records,
                ["skill_id", "canonical_name", "category", "difficulty", "est_hours", "free_resources_json"],
                """ON CONFLICT(skill_id) DO UPDATE SET
                    canonical_name = excluded.canonical_name,
                    category = excluded.category,
                    difficulty = excluded.difficulty,
                    est_hours = excluded.est_hours,
                    free_resources_json = excluded.free_resources_json""",
                chunk_size=50
            )
        else:
            sql = """
            INSERT INTO skills (skill_id, canonical_name, category, difficulty, est_hours, free_resources_json)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(skill_id) DO UPDATE SET
                canonical_name = excluded.canonical_name,
                category = excluded.category,
                difficulty = excluded.difficulty,
                est_hours = excluded.est_hours,
                free_resources_json = excluded.free_resources_json
            """
            self.db.execute_many(sql, skills_records)
        print(f"Loaded {len(skills_records)} standard skills into skills table.")

    def run_pipeline(self) -> dict:
        start_time = time.time()
        print("=== Starting Job Market ETL Pipeline ===")

        # 1. Load Skills Metadata
        self.load_taxonomy_skills()

        # 2. Clean & Deduplicate Data
        cleaned_df, audit = self.cleaner.clean_and_validate()
        
        # Save processed CSV
        os.makedirs("data/processed", exist_ok=True)
        cleaned_df.to_csv("data/processed/indian_tech_jobs_cleaned.csv", index=False)

        # 3. Populate Unique Companies
        companies = cleaned_df[["company_name", "industry"]].drop_duplicates(subset=["company_name"])
        company_records = list(companies.itertuples(index=False, name=None))
        if self.db.use_neon:
            from database.sync_verified_realtime_to_neon import batch_run_neon
            batch_run_neon(self.db, "INSERT INTO companies (name, industry)", company_records, ["name", "industry"], "ON CONFLICT (name) DO NOTHING", chunk_size=60)
        else:
            self.db.execute_many(
                "INSERT INTO companies (name, industry) VALUES (?, ?) ON CONFLICT(name) DO NOTHING",
                company_records
            )
        print(f"Synced {len(company_records)} companies.")

        # 4. Populate Unique Roles
        roles = cleaned_df[["standardized_role"]].drop_duplicates()
        role_records = [(r, "Technical") for r in roles["standardized_role"]]
        if self.db.use_neon:
            batch_run_neon(self.db, "INSERT INTO roles (role_name, category)", role_records, ["role_name", "category"], "ON CONFLICT (role_name) DO NOTHING", chunk_size=50)
        else:
            self.db.execute_many(
                "INSERT INTO roles (role_name, category) VALUES (?, ?) ON CONFLICT(role_name) DO NOTHING",
                role_records
            )
        print(f"Synced {len(role_records)} benchmark roles.")

        # Build ID lookups for foreign keys
        comp_df = self.db.execute_query("SELECT company_id, name FROM companies")
        comp_map = dict(zip(comp_df["name"], comp_df["company_id"]))

        role_df = self.db.execute_query("SELECT role_id, role_name FROM roles")
        role_map = dict(zip(role_df["role_name"], role_df["role_id"]))

        # Check pre-existing job postings before ingestion to support incremental processing
        pre_existing_jobs = set(self.db.execute_query("SELECT job_id FROM job_postings")["job_id"].tolist())
        unmapped_df = cleaned_df[~cleaned_df["job_id"].isin(pre_existing_jobs)]

        # 5. Populate Job Postings (preserving application_url, check date, work mode, experience tier, and description)
        job_records = []
        for row in cleaned_df.itertuples(index=False):
            s_min = None if pd.isna(row.salary_min_lpa) else float(row.salary_min_lpa)
            s_max = None if pd.isna(row.salary_max_lpa) else float(row.salary_max_lpa)
            s_avg = None if pd.isna(row.salary_avg_lpa) else float(row.salary_avg_lpa)
            app_url = getattr(row, "application_url", None)
            app_url = app_url if (isinstance(app_url, str) and app_url.strip()) else None
            job_records.append((
                row.job_id,
                row.job_title,
                role_map.get(row.standardized_role),
                comp_map.get(row.company_name),
                row.location,
                int(row.experience_min),
                int(row.experience_max),
                s_min,
                s_max,
                s_avg,
                int(row.salary_disclosed),
                getattr(row, "job_description", "") or "",
                row.posted_date,
                getattr(row, "last_checked_date", row.posted_date),
                getattr(row, "status", "active"),
                app_url,
                getattr(row, "work_mode", "In-Office"),
                getattr(row, "experience_tier", "Fresher / Entry"),
                getattr(row, "eligibility_degree", "B.E / B.Tech / B.Sc / Graduate"),
                getattr(row, "graduation_year", "2024 - 2026 Batch"),
                getattr(row, "deadline", "2026-12-31"),
                getattr(row, "source_posting_id", row.job_id),
                row.source
            ))

        job_cols = [
            "job_id", "job_title", "role_id", "company_id", "location",
            "experience_min", "experience_max", "salary_min_lpa", "salary_max_lpa",
            "salary_avg_lpa", "salary_disclosed", "job_description", "posted_date",
            "last_checked_date", "status", "application_url", "work_mode", "experience_tier",
            "eligibility_degree", "graduation_year", "deadline", "source_posting_id", "source"
        ]
        if self.db.use_neon:
            from database.sync_verified_realtime_to_neon import batch_run_neon
            batch_run_neon(
                self.db,
                f"INSERT INTO job_postings ({', '.join(job_cols)})",
                job_records,
                job_cols,
                """ON CONFLICT(job_id) DO UPDATE SET
                    job_title = excluded.job_title,
                    salary_min_lpa = excluded.salary_min_lpa,
                    salary_max_lpa = excluded.salary_max_lpa,
                    salary_avg_lpa = excluded.salary_avg_lpa,
                    salary_disclosed = excluded.salary_disclosed,
                    job_description = excluded.job_description,
                    posted_date = excluded.posted_date,
                    last_checked_date = excluded.last_checked_date,
                    status = excluded.status,
                    application_url = COALESCE(excluded.application_url, job_postings.application_url),
                    work_mode = excluded.work_mode,
                    experience_tier = excluded.experience_tier,
                    source = excluded.source""",
                chunk_size=60
            )
        else:
            self.db.execute_many("""
                INSERT INTO job_postings (
                    job_id, job_title, role_id, company_id, location,
                    experience_min, experience_max, salary_min_lpa, salary_max_lpa,
                    salary_avg_lpa, salary_disclosed, job_description, posted_date,
                    last_checked_date, status, application_url, work_mode, experience_tier,
                    eligibility_degree, graduation_year, deadline, source_posting_id, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    job_title = excluded.job_title,
                    salary_min_lpa = excluded.salary_min_lpa,
                    salary_max_lpa = excluded.salary_max_lpa,
                    salary_avg_lpa = excluded.salary_avg_lpa,
                    salary_disclosed = excluded.salary_disclosed,
                    job_description = excluded.job_description,
                    posted_date = excluded.posted_date,
                    last_checked_date = excluded.last_checked_date,
                    status = excluded.status,
                    application_url = COALESCE(excluded.application_url, job_postings.application_url),
                    work_mode = excluded.work_mode,
                    experience_tier = excluded.experience_tier,
                    source = excluded.source
            """, job_records)
        print(f"Ingested {len(job_records)} job postings.")

        # 6. Incremental Skill Extraction & Bridge Table Population (with Required/Preferred classification)
        if not unmapped_df.empty:
            print(f"Extracting skill associations for {len(unmapped_df)} newly discovered postings (skipping {len(cleaned_df) - len(unmapped_df)} pre-existing)...")
            raw_pairs = self.extractor.process_records(unmapped_df)
            # Group per job so top 3 skills are marked 'Required' and others 'Preferred'
            by_job = {}
            for jid, sid in raw_pairs:
                by_job.setdefault(jid, []).append(sid)
            classified_pairs = []
            for jid, sids in by_job.items():
                for idx_s, sid in enumerate(sids):
                    stype = "Required" if idx_s < 3 else "Preferred"
                    classified_pairs.append((jid, sid, stype))
            if self.db.use_neon:
                batch_run_neon(
                    self.db,
                    "INSERT INTO job_skills (job_id, skill_id, skill_type)",
                    classified_pairs,
                    ["job_id", "skill_id", "skill_type"],
                    "ON CONFLICT(job_id, skill_id) DO NOTHING",
                    chunk_size=150
                )
            else:
                self.db.execute_many(
                    "INSERT INTO job_skills (job_id, skill_id, skill_type) VALUES (?, ?, ?) ON CONFLICT(job_id, skill_id) DO NOTHING",
                    classified_pairs
                )
            job_skill_pairs = classified_pairs
            print(f"Mapped {len(job_skill_pairs)} new job-skill associations into bridge table.")
        else:
            job_skill_pairs = []
            print(f"Incremental Check: All {len(cleaned_df)} postings already indexed in database. Redundant skill extraction bypassed (0 ms)!")

        # 7. Record Ingestion Log
        duration = round(time.time() - start_time, 2)
        audit["duration_seconds"] = duration
        self.db.execute_non_query("""
            INSERT INTO etl_logs (
                batch_id, timestamp, total_rows_read, valid_rows_imported,
                duplicates_dropped, invalid_rows_logged, status, details
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            audit["batch_id"],
            audit["timestamp"],
            audit["total_rows_read"],
            audit["valid_rows_imported"],
            audit["duplicates_dropped"],
            audit["invalid_rows_logged"],
            audit["status"],
            f"Execution time: {duration}s | Skill associations: {len(job_skill_pairs)}"
        ))

        kpis = self.db.get_kpis()
        print(f"=== ETL Pipeline Complete in {duration}s ===")
        print("System KPIs:", kpis)
        return {"audit": audit, "kpis": kpis}

if __name__ == "__main__":
    loader = PipelineLoader()
    result = loader.run_pipeline()
    print("Pipeline result:", result)
