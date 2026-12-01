import os
import sys
import time
import sqlite3
import urllib.parse
import ssl
from typing import List, Dict, Any
import pg8000.native
from dotenv import load_dotenv

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(PROJECT_ROOT, ".env.local"))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

SQLITE_PATH = os.path.join(PROJECT_ROOT, "database", "job_market.db")

def get_neon_connection():
    db_url = os.getenv("DATABASE_URL_UNPOOLED") or os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("DATABASE_URL not found in environment!")
    p = urllib.parse.urlparse(db_url)
    ssl_ctx = ssl.create_default_context()
    return pg8000.native.Connection(
        user=p.username,
        password=p.password,
        host=p.hostname,
        port=p.port or 5432,
        database=p.path.lstrip("/"),
        ssl_context=ssl_ctx
    )

def ensure_postgres_schema(con: pg8000.native.Connection):
    print("Ensuring PostgreSQL schema and tables in Neon...")
    schema_stmts = [
        """
        CREATE TABLE IF NOT EXISTS companies (
            company_id INTEGER PRIMARY KEY,
            name VARCHAR(255) NOT NULL UNIQUE,
            industry VARCHAR(100)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS roles (
            role_id INTEGER PRIMARY KEY,
            role_name VARCHAR(150) NOT NULL UNIQUE,
            category VARCHAR(100)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS skills (
            skill_id VARCHAR(50) PRIMARY KEY,
            canonical_name VARCHAR(100) NOT NULL UNIQUE,
            category VARCHAR(100),
            difficulty VARCHAR(50) DEFAULT 'Beginner',
            est_hours INTEGER DEFAULT 20,
            free_resources_json TEXT
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS skill_learning_tasks (
            task_id SERIAL PRIMARY KEY,
            skill_name VARCHAR(100) UNIQUE NOT NULL,
            prerequisite_name VARCHAR(100),
            practical_exercise TEXT NOT NULL,
            free_resource_title VARCHAR(255),
            free_resource_url VARCHAR(500)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS job_postings (
            job_id VARCHAR(50) PRIMARY KEY,
            job_title VARCHAR(255) NOT NULL,
            role_id INTEGER REFERENCES roles(role_id),
            company_id INTEGER REFERENCES companies(company_id),
            location VARCHAR(100),
            experience_min INTEGER DEFAULT 0,
            experience_max INTEGER,
            salary_min_lpa NUMERIC(6,2),
            salary_max_lpa NUMERIC(6,2),
            salary_avg_lpa NUMERIC(6,2),
            salary_disclosed INTEGER DEFAULT 0,
            job_description TEXT,
            posted_date VARCHAR(20),
            last_checked_date VARCHAR(20),
            status VARCHAR(20) DEFAULT 'active',
            application_url TEXT,
            work_mode VARCHAR(50) DEFAULT 'In-Office',
            experience_tier VARCHAR(50) DEFAULT 'Fresher / Entry',
            eligibility_degree VARCHAR(200),
            graduation_year VARCHAR(100),
            deadline VARCHAR(50),
            source_posting_id VARCHAR(100),
            source VARCHAR(100),
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS job_skills (
            job_id VARCHAR(50) REFERENCES job_postings(job_id) ON DELETE CASCADE,
            skill_id VARCHAR(50) REFERENCES skills(skill_id) ON DELETE CASCADE,
            skill_type VARCHAR(20) DEFAULT 'Required',
            original_phrase VARCHAR(100),
            PRIMARY KEY (job_id, skill_id)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS student_applications (
            application_id SERIAL PRIMARY KEY,
            student_id VARCHAR(100) DEFAULT 'student_default',
            job_id VARCHAR(50) REFERENCES job_postings(job_id) ON DELETE CASCADE,
            stage VARCHAR(50) DEFAULT 'Saved',
            notes TEXT,
            applied_date VARCHAR(50),
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_id, job_id)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS application_clicks (
            click_id SERIAL PRIMARY KEY,
            job_id VARCHAR(50) REFERENCES job_postings(job_id) ON DELETE CASCADE,
            clicked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            referrer VARCHAR(255)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS etl_logs (
            log_id SERIAL PRIMARY KEY,
            batch_id VARCHAR(100),
            timestamp VARCHAR(50),
            total_rows_read INTEGER,
            valid_rows_imported INTEGER,
            duplicates_dropped INTEGER,
            invalid_rows_logged INTEGER,
            status VARCHAR(50),
            details TEXT
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS employer_submissions (
            submission_id SERIAL PRIMARY KEY,
            company_name VARCHAR(255) NOT NULL,
            website VARCHAR(255),
            contact_email VARCHAR(255),
            job_title VARCHAR(255) NOT NULL,
            role_category VARCHAR(100) NOT NULL,
            city VARCHAR(100) NOT NULL,
            work_mode VARCHAR(50) DEFAULT 'In-Office',
            experience_tier VARCHAR(50) DEFAULT 'Fresher / Entry',
            eligibility_degree VARCHAR(200),
            graduation_year VARCHAR(100),
            deadline VARCHAR(50),
            application_url VARCHAR(500) NOT NULL,
            salary_lpa NUMERIC(6,2),
            required_skills TEXT,
            preferred_skills TEXT,
            job_description TEXT,
            status VARCHAR(50) DEFAULT 'Pending',
            submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """,
        # Indexes for fast search & aggregations
        "CREATE INDEX IF NOT EXISTS idx_jobs_role_status ON job_postings(role_id, status);",
        "CREATE INDEX IF NOT EXISTS idx_jobs_location ON job_postings(location);",
        "CREATE INDEX IF NOT EXISTS idx_jobs_status ON job_postings(status);",
        "CREATE INDEX IF NOT EXISTS idx_job_skills_skill ON job_skills(skill_id);",
        # Ensure flexible column lengths to prevent truncation errors
        "ALTER TABLE job_postings ALTER COLUMN location TYPE TEXT;",
        "ALTER TABLE job_postings ALTER COLUMN source TYPE TEXT;",
        "ALTER TABLE job_postings ALTER COLUMN source_posting_id TYPE TEXT;",
        "ALTER TABLE job_postings ALTER COLUMN graduation_year TYPE TEXT;",
        "ALTER TABLE job_postings ALTER COLUMN eligibility_degree TYPE TEXT;",
        "ALTER TABLE job_postings ALTER COLUMN work_mode TYPE TEXT;",
        "ALTER TABLE job_postings ALTER COLUMN experience_tier TYPE TEXT;",
        "ALTER TABLE job_postings ALTER COLUMN posted_date TYPE TEXT;",
        "ALTER TABLE job_postings ALTER COLUMN last_checked_date TYPE TEXT;",
        "ALTER TABLE job_postings ALTER COLUMN deadline TYPE TEXT;"
    ]
    for stmt in schema_stmts:
        con.run(stmt)
    print("Schema verified successfully on Neon Postgres.")

def migrate_data():
    t_start = time.time()
    print(f"Opening SQLite database at {SQLITE_PATH}...")
    sconn = sqlite3.connect(SQLITE_PATH)
    sconn.row_factory = sqlite3.Row
    scur = sconn.cursor()

    pconn = get_neon_connection()
    ensure_postgres_schema(pconn)

    # 1. Migrate Roles (10 rows)
    roles = [dict(r) for r in scur.execute("SELECT * FROM roles").fetchall()]
    print(f"Migrating {len(roles)} benchmark roles...")
    for r in roles:
        pconn.run(
            "INSERT INTO roles (role_id, role_name, category) VALUES (:role_id, :role_name, :category) ON CONFLICT (role_id) DO UPDATE SET role_name=EXCLUDED.role_name, category=EXCLUDED.category;",
            role_id=r["role_id"], role_name=r["role_name"], category=r.get("category")
        )

    # 2. Migrate Skills (20 rows)
    skills = [dict(r) for r in scur.execute("SELECT * FROM skills").fetchall()]
    print(f"Migrating {len(skills)} canonical skills...")
    for s in skills:
        pconn.run(
            "INSERT INTO skills (skill_id, canonical_name, category, difficulty, est_hours, free_resources_json) VALUES (:skill_id, :canonical_name, :category, :difficulty, :est_hours, :free_resources_json) ON CONFLICT (skill_id) DO NOTHING;",
            skill_id=s["skill_id"], canonical_name=s["canonical_name"], category=s.get("category"), difficulty=s.get("difficulty"), est_hours=s.get("est_hours") or 20, free_resources_json=s.get("free_resources_json")
        )

    # 3. Migrate Learning Tasks (13 rows)
    tasks = [dict(r) for r in scur.execute("SELECT * FROM skill_learning_tasks").fetchall()]
    print(f"Migrating {len(tasks)} skill learning tasks...")
    for t in tasks:
        pconn.run(
            """
            INSERT INTO skill_learning_tasks (skill_name, prerequisite_name, practical_exercise, free_resource_title, free_resource_url)
            VALUES (:skill_name, :prerequisite_name, :practical_exercise, :free_resource_title, :free_resource_url)
            ON CONFLICT (skill_name) DO UPDATE SET
                prerequisite_name = EXCLUDED.prerequisite_name,
                practical_exercise = EXCLUDED.practical_exercise,
                free_resource_title = EXCLUDED.free_resource_title,
                free_resource_url = EXCLUDED.free_resource_url;
            """,
            skill_name=t["skill_name"], prerequisite_name=t.get("prerequisite_name"),
            practical_exercise=t["practical_exercise"], free_resource_title=t.get("free_resource_title"),
            free_resource_url=t.get("free_resource_url")
        )

    # 4. Migrate Companies in Batches (3,944 rows)
    companies = [dict(r) for r in scur.execute("SELECT company_id, name, industry FROM companies").fetchall()]
    print(f"Migrating {len(companies)} companies in batches of 500...")
    batch_size = 500
    for i in range(0, len(companies), batch_size):
        batch = companies[i:i + batch_size]
        # Construct multi-row VALUES query
        val_clauses = []
        params = {}
        for idx, c in enumerate(batch):
            k_id = f"id_{idx}"
            k_name = f"name_{idx}"
            k_ind = f"ind_{idx}"
            val_clauses.append(f"(:{k_id}, :{k_name}, :{k_ind})")
            params[k_id] = c["company_id"]
            params[k_name] = c["name"]
            params[k_ind] = c.get("industry")
        sql = f"INSERT INTO companies (company_id, name, industry) VALUES {', '.join(val_clauses)} ON CONFLICT (company_id) DO NOTHING;"
        pconn.run(sql, **params)
        print(f" -> Companies: {min(i + batch_size, len(companies))} / {len(companies)} synced")

    # 5. Migrate Job Postings Delta
    print("Checking existing job postings in Neon Postgres...")
    existing_job_ids = set(r[0] for r in pconn.run("SELECT job_id FROM job_postings;"))
    total_in_sqlite = scur.execute("SELECT COUNT(*) FROM job_postings").fetchone()[0]
    print(f"Total in SQLite: {total_in_sqlite}, Already in Neon: {len(existing_job_ids)}")
    
    scur.execute("SELECT * FROM job_postings")
    all_jobs = [dict(r) for r in scur.fetchall()]
    missing_jobs = [j for j in all_jobs if j["job_id"] not in existing_job_ids]
    print(f"Migrating {len(missing_jobs)} remaining job postings...")

    batch_size = 500
    for i in range(0, len(missing_jobs), batch_size):
        batch = missing_jobs[i:i + batch_size]
        val_clauses = []
        params = {}
        cols = [
            "job_id", "job_title", "role_id", "company_id", "location", "experience_min", "experience_max",
            "salary_min_lpa", "salary_max_lpa", "salary_avg_lpa", "salary_disclosed", "posted_date",
            "last_checked_date", "status", "application_url", "work_mode", "experience_tier",
            "eligibility_degree", "graduation_year", "deadline", "source_posting_id", "source"
        ]
        for idx, j in enumerate(batch):
            prefix = f"j_{idx}_"
            clause = "(" + ", ".join([f":{prefix}{c}" for c in cols]) + ")"
            val_clauses.append(clause)
            for c in cols:
                params[f"{prefix}{c}"] = j.get(c)

        cols_str = ", ".join(cols)
        sql = f"INSERT INTO job_postings ({cols_str}) VALUES {', '.join(val_clauses)} ON CONFLICT (job_id) DO NOTHING;"
        pconn.run(sql, **params)
        print(f" -> Inserted {min(i + batch_size, len(missing_jobs))} / {len(missing_jobs)} jobs")

    # 6. Migrate Job Skills Bridge (227 rows)
    job_skills = [dict(r) for r in scur.execute("SELECT * FROM job_skills").fetchall()]
    print(f"Migrating {len(job_skills)} job_skills bridge rows...")
    if job_skills:
        val_clauses = []
        params = {}
        for idx, js in enumerate(job_skills):
            prefix = f"js_{idx}_"
            val_clauses.append(f"(:{prefix}job_id, :{prefix}skill_id, :{prefix}skill_type, :{prefix}original_phrase)")
            params[f"{prefix}job_id"] = js["job_id"]
            params[f"{prefix}skill_id"] = js["skill_id"]
            params[f"{prefix}skill_type"] = js.get("skill_type") or "Required"
            params[f"{prefix}original_phrase"] = js.get("original_phrase")
        sql = f"INSERT INTO job_skills (job_id, skill_id, skill_type, original_phrase) VALUES {', '.join(val_clauses)} ON CONFLICT (job_id, skill_id) DO NOTHING;"
        pconn.run(sql, **params)

    # 6.1 Migrate ETL Logs
    etl_logs = [dict(r) for r in scur.execute("SELECT * FROM etl_logs").fetchall()]
    existing_batches = set(r[0] for r in pconn.run("SELECT batch_id FROM etl_logs;"))
    for log in etl_logs:
        if log["batch_id"] not in existing_batches:
            pconn.run(
                """
                INSERT INTO etl_logs (batch_id, timestamp, total_rows_read, valid_rows_imported, duplicates_dropped, invalid_rows_logged, status, details)
                VALUES (:batch_id, :timestamp, :total_rows_read, :valid_rows_imported, :duplicates_dropped, :invalid_rows_logged, :status, :details);
                """,
                batch_id=log["batch_id"], timestamp=log["timestamp"],
                total_rows_read=log["total_rows_read"], valid_rows_imported=log["valid_rows_imported"],
                duplicates_dropped=log["duplicates_dropped"], invalid_rows_logged=log["invalid_rows_logged"],
                status=log["status"], details=log["details"]
            )

    # 6.2 Migrate Student Applications
    student_apps = [dict(r) for r in scur.execute("SELECT * FROM student_applications").fetchall()]
    for sa in student_apps:
        pconn.run(
            """
            INSERT INTO student_applications (student_id, job_id, stage, notes, applied_date)
            VALUES (:student_id, :job_id, :stage, :notes, :applied_date)
            ON CONFLICT (student_id, job_id) DO NOTHING;
            """,
            student_id=sa["student_id"], job_id=sa["job_id"],
            stage=sa["stage"], notes=sa.get("notes"), applied_date=sa.get("applied_date")
        )

    # 6.3 Sync SERIAL sequences for future online inserts
    pconn.run("SELECT setval(pg_get_serial_sequence('companies', 'company_id'), COALESCE((SELECT MAX(company_id) FROM companies), 1));")
    pconn.run("SELECT setval(pg_get_serial_sequence('roles', 'role_id'), COALESCE((SELECT MAX(role_id) FROM roles), 1));")
    pconn.run("SELECT setval(pg_get_serial_sequence('etl_logs', 'log_id'), COALESCE((SELECT MAX(log_id) FROM etl_logs), 1));")
    pconn.run("SELECT setval(pg_get_serial_sequence('employer_submissions', 'submission_id'), COALESCE((SELECT MAX(submission_id) FROM employer_submissions), 1));")
    pconn.run("SELECT setval(pg_get_serial_sequence('student_applications', 'application_id'), COALESCE((SELECT MAX(application_id) FROM student_applications), 1));")

    # 7. Verification Audit on Neon Postgres
    audit_sql = """
    SELECT 
        (SELECT COUNT(*) FROM roles) as total_roles,
        (SELECT COUNT(*) FROM skills) as total_skills,
        (SELECT COUNT(*) FROM companies) as total_companies,
        (SELECT COUNT(*) FROM job_postings) as total_jobs,
        (SELECT COUNT(*) FROM job_postings WHERE status='active') as active_jobs,
        (SELECT COUNT(*) FROM job_skills) as total_job_skills,
        (SELECT COUNT(*) FROM skill_learning_tasks) as total_tasks,
        (SELECT AVG(salary_avg_lpa) FROM job_postings WHERE salary_avg_lpa > 0) as avg_salary;
    """
    audit = pconn.run(audit_sql)[0]
    pconn.close()
    sconn.close()

    elapsed = round(time.time() - t_start, 2)
    print("\n==================================================")
    print("MIGRATION TO NEON POSTGRES COMPLETE!")
    print(f"Elapsed Time: {elapsed} seconds")
    print("Neon Postgres Verification Metrics:")
    print(f" - Total Benchmark Roles:    {audit[0]}")
    print(f" - Total Canonical Skills:    {audit[1]}")
    print(f" - Total Unique Companies:    {audit[2]}")
    print(f" - Total Job Postings:        {audit[3]}")
    print(f" - Active Canonical Postings: {audit[4]}")
    print(f" - Classified Job Skills:     {audit[5]}")
    print(f" - Skill Learning Tasks:      {audit[6]}")
    print(f" - Average Disclosed CTC:     {round(float(audit[7]), 2)} LPA")
    print("==================================================")

if __name__ == "__main__":
    migrate_data()
