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
        self.db.execute_many(
            "INSERT INTO companies (name, industry) VALUES (?, ?) ON CONFLICT(name) DO NOTHING",
            company_records
        )
        print(f"Synced {len(company_records)} companies.")

        # 4. Populate Unique Roles
        roles = cleaned_df[["standardized_role"]].drop_duplicates()
        role_records = [(r, "Technical") for r in roles["standardized_role"]]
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

        # 5. Populate Job Postings
        job_records = []
        for row in cleaned_df.itertuples(index=False):
            job_records.append((
                row.job_id,
                row.job_title,
                role_map.get(row.standardized_role),
                comp_map.get(row.company_name),
                row.location,
                row.experience_min,
                row.experience_max,
                row.salary_min_lpa,
                row.salary_max_lpa,
                row.salary_avg_lpa,
                row.salary_disclosed,
                row.job_description,
                row.posted_date,
                row.source
            ))

        self.db.execute_many("""
            INSERT INTO job_postings (
                job_id, job_title, role_id, company_id, location,
                experience_min, experience_max, salary_min_lpa, salary_max_lpa,
                salary_avg_lpa, salary_disclosed, job_description, posted_date, source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                job_title = excluded.job_title,
                salary_min_lpa = excluded.salary_min_lpa,
                salary_max_lpa = excluded.salary_max_lpa,
                salary_avg_lpa = excluded.salary_avg_lpa,
                salary_disclosed = excluded.salary_disclosed,
                job_description = excluded.job_description,
                posted_date = excluded.posted_date,
                source = excluded.source
        """, job_records)
        print(f"Ingested {len(job_records)} job postings.")

        # 6. Incremental Skill Extraction & Bridge Table Population (High-Performance)
        if not unmapped_df.empty:
            print(f"Extracting skill associations for {len(unmapped_df)} newly discovered postings (skipping {len(cleaned_df) - len(unmapped_df)} pre-existing)...")
            job_skill_pairs = self.extractor.process_records(unmapped_df)
            self.db.execute_many(
                "INSERT INTO job_skills (job_id, skill_id) VALUES (?, ?) ON CONFLICT(job_id, skill_id) DO NOTHING",
                job_skill_pairs
            )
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
