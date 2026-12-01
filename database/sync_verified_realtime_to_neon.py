import os
import sys
import time
import json
import pandas as pd
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.db_manager import DatabaseManager, DEFAULT_LEARNING_TASKS
from etl.realtime_fetcher import RealtimeJobFetcher
from etl.cleaner import DataCleaner
from etl.skill_extractor import SkillExtractor, TAXONOMY_PATH


def batch_run_neon(db: DatabaseManager, sql_prefix: str, rows: list, col_names: list, conflict_clause: str, chunk_size: int = 80):
    """Fast multi-row parameterized upsert on Neon Lakebase Postgres."""
    if not rows:
        return
    with db._neon_lock:
        con = db._get_active_neon_connection()
        for i in range(0, len(rows), chunk_size):
            chunk = rows[i:i + chunk_size]
            val_clauses = []
            params = {}
            for r_idx, row in enumerate(chunk):
                placeholders = []
                for c_idx, col in enumerate(col_names):
                    k = f"p_{r_idx}_{c_idx}"
                    placeholders.append(f":{k}")
                    params[k] = row[c_idx]
                val_clauses.append("(" + ", ".join(placeholders) + ")")
            full_sql = f"{sql_prefix} VALUES {', '.join(val_clauses)} {conflict_clause};"
            try:
                con.run(full_sql, **params)
            except Exception:
                db._reset_neon_connection()
                con = db._get_active_neon_connection()
                con.run(full_sql, **params)


def run_verified_realtime_refresh():
    t0 = time.time()
    db = DatabaseManager()
    if not db.use_neon:
        raise RuntimeError("Neon DATABASE_URL must be active for sync_verified_realtime_to_neon!")

    print("=== 1. Updating Verified Learning Resource URLs in Neon Postgres ===")
    for item in DEFAULT_LEARNING_TASKS:
        db.execute_non_query("""
            INSERT INTO skill_learning_tasks (skill_name, prerequisite_name, practical_exercise, free_resource_title, free_resource_url)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(skill_name) DO UPDATE SET
                prerequisite_name = excluded.prerequisite_name,
                practical_exercise = excluded.practical_exercise,
                free_resource_title = excluded.free_resource_title,
                free_resource_url = excluded.free_resource_url
        """, (
            item["skill_name"],
            item["prerequisite_name"],
            item["practical_exercise"],
            item["free_resource_title"],
            item["free_resource_url"]
        ))
    print(f" -> Updated {len(DEFAULT_LEARNING_TASKS)} skill_learning_tasks rows.")

    print("\n=== 2. Removing Stale Demo / 404 / Unlinked Synthetic Rows from Neon ===")
    db.execute_non_query("DELETE FROM job_postings WHERE job_id LIKE 'STARTUP_%' OR job_id LIKE 'NAUKRI_MAJ_%'")
    db.execute_non_query("DELETE FROM job_postings WHERE (job_id LIKE 'LIVE_ARB_%' OR job_id LIKE 'LIVE_REM_%' OR job_id LIKE 'INTERNSHALA_%') AND (application_url IS NULL OR application_url = '')")
    print(" -> Removed demo STARTUP_*, NAUKRI_MAJ_*, and unlinked stale LIVE/INTERNSHALA rows.")

    print("\n=== 3. Fetching Fresh Real-Time Jobs from Official ATS Boards & Live Portals ===")
    live_csv = os.path.join(PROJECT_ROOT, "data", "raw", "live_verified_realtime_jobs.csv")
    if os.path.exists(live_csv) and (time.time() - os.path.getmtime(live_csv)) < 3600 and os.path.getsize(live_csv) > 10000:
        print(f"Using freshly fetched live dataset from {live_csv}")
    else:
        fetcher = RealtimeJobFetcher()
        live_csv = fetcher.build_live_only_dataset()
    cleaner = DataCleaner(raw_csv_path=live_csv)
    cleaned_df, audit = cleaner.clean_and_validate()

    # Reset idle Neon socket before bulk upserts
    with db._neon_lock:
        db._reset_neon_connection()

    print(f"\n=== 4. Fast Batch-Loading {len(cleaned_df)} Live Real-Time Postings into Neon ===")
    # Ensure companies
    companies = cleaned_df[["company_name", "industry"]].drop_duplicates(subset=["company_name"])
    comp_rows = [(str(r.company_name), str(r.industry)) for r in companies.itertuples(index=False)]
    batch_run_neon(db, "INSERT INTO companies (name, industry)", comp_rows, ["name", "industry"], "ON CONFLICT (name) DO NOTHING", chunk_size=50)

    # Ensure roles
    roles = cleaned_df[["standardized_role"]].drop_duplicates()
    role_rows = [(str(r), "Technical") for r in roles["standardized_role"]]
    batch_run_neon(db, "INSERT INTO roles (role_name, category)", role_rows, ["role_name", "category"], "ON CONFLICT (role_name) DO NOTHING")

    # Lookup IDs
    comp_df = db.execute_query("SELECT company_id, name FROM companies")
    comp_map = dict(zip(comp_df["name"], comp_df["company_id"]))
    role_df = db.execute_query("SELECT role_id, role_name FROM roles")
    role_map = dict(zip(role_df["role_name"], role_df["role_id"]))

    job_cols = [
        "job_id", "job_title", "role_id", "company_id", "location",
        "experience_min", "experience_max", "salary_min_lpa", "salary_max_lpa",
        "salary_avg_lpa", "salary_disclosed", "job_description", "posted_date",
        "last_checked_date", "status", "application_url", "work_mode", "experience_tier",
        "eligibility_degree", "graduation_year", "deadline", "source_posting_id", "source"
    ]
    job_rows = []
    for row in cleaned_df.itertuples(index=False):
        s_min = None if pd.isna(row.salary_min_lpa) else float(row.salary_min_lpa)
        s_max = None if pd.isna(row.salary_max_lpa) else float(row.salary_max_lpa)
        s_avg = None if pd.isna(row.salary_avg_lpa) else float(row.salary_avg_lpa)
        job_rows.append((
            str(row.job_id),
            str(row.job_title)[:250],
            int(role_map.get(row.standardized_role, 1)),
            int(comp_map.get(row.company_name, 1)),
            str(row.location),
            int(row.experience_min),
            int(row.experience_max),
            s_min,
            s_max,
            s_avg,
            int(row.salary_disclosed),
            str(row.job_description),
            str(row.posted_date),
            str(row.last_checked_date),
            str(row.status),
            str(row.application_url),
            str(row.work_mode),
            str(row.experience_tier),
            str(row.eligibility_degree),
            str(row.graduation_year),
            str(row.deadline),
            str(row.source_posting_id),
            str(row.source),
        ))

    batch_run_neon(
        db,
        f"INSERT INTO job_postings ({', '.join(job_cols)})",
        job_rows,
        job_cols,
        """ON CONFLICT (job_id) DO UPDATE SET
            job_title = excluded.job_title,
            job_description = excluded.job_description,
            last_checked_date = excluded.last_checked_date,
            status = excluded.status,
            application_url = excluded.application_url,
            work_mode = excluded.work_mode,
            experience_tier = excluded.experience_tier,
            source = excluded.source""",
        chunk_size=60
    )
    print(f" -> Upserted {len(job_rows)} real-time job postings in Neon Postgres.")

    print("\n=== 5. Extracting & Classifying Skills for All Real-Time Postings ===")
    extractor = SkillExtractor(TAXONOMY_PATH)
    raw_pairs = extractor.process_records(cleaned_df)
    by_job = {}
    for jid, sid in raw_pairs:
        by_job.setdefault(jid, []).append(sid)
    skill_rows = []
    for jid, sids in by_job.items():
        for idx_s, sid in enumerate(sids):
            stype = "Required" if idx_s < 3 else "Preferred"
            skill_rows.append((jid, sid, stype))

    batch_run_neon(
        db,
        "INSERT INTO job_skills (job_id, skill_id, skill_type)",
        skill_rows,
        ["job_id", "skill_id", "skill_type"],
        "ON CONFLICT (job_id, skill_id) DO UPDATE SET skill_type = excluded.skill_type",
        chunk_size=150
    )
    print(f" -> Mapped {len(skill_rows)} classified job_skills rows in Neon Postgres.")

    # Sync sequences & log audit
    for tbl, col in [("companies", "company_id"), ("roles", "role_id"), ("etl_logs", "log_id")]:
        db.execute_query(f"SELECT setval(pg_get_serial_sequence('{tbl}', '{col}'), COALESCE((SELECT MAX({col}) FROM {tbl}), 1));")

    duration = round(time.time() - t0, 2)
    db.execute_non_query("""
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
        "SUCCESS",
        f"Live ATS & Portal Real-Time Sync in {duration}s | Skill associations: {len(skill_rows)}"
    ))

    # Print breakdown
    src_df = db.execute_query("""
        SELECT source, COUNT(*) as cnt,
               SUM(CASE WHEN application_url IS NOT NULL AND application_url != '' THEN 1 ELSE 0 END) as with_url
        FROM job_postings
        GROUP BY source
        ORDER BY with_url DESC, cnt DESC
    """)
    print("\n=== 6. Live Neon Postgres Source Breakdown ===")
    print(src_df.to_string())

    # Verify a live sample of application_urls across every live source
    sample_df = db.execute_query("""
        SELECT job_id, job_title, location, application_url, source
        FROM job_postings
        WHERE application_url IS NOT NULL AND application_url != ''
        ORDER BY last_checked_date DESC, job_id
        LIMIT 30
    """)
    print(f"\n=== 7. HTTP-Verifying {len(sample_df)} Live Application URLs ===")
    def verify_u(row):
        try:
            r = requests.get(row["application_url"], timeout=8, headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=True)
            return (row["job_id"], row["source"], r.status_code, row["application_url"])
        except Exception as e:
            return (row["job_id"], row["source"], f"ERR:{type(e).__name__}", row["application_url"])

    ok_u = 0
    bad_u = 0
    with ThreadPoolExecutor(max_workers=10) as ex:
        for jid, src, code, u in ex.map(verify_u, sample_df.to_dict("records")):
            if code == 200:
                ok_u += 1
            else:
                bad_u += 1
                print(f"  [BAD {code}] {jid} ({src}) -> {u}")
    print(f"Live URL Verification Result: {ok_u}/{len(sample_df)} returned 200 OK ({bad_u} failures).")


if __name__ == "__main__":
    run_verified_realtime_refresh()
