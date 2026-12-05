import os
import sqlite3
import urllib.parse
import ssl
import threading
from typing import Optional, Dict, Any, List
import pandas as pd
from dotenv import load_dotenv

# Load environment from project root
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(PROJECT_ROOT, ".env.local"))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

DB_PATH = os.path.join(os.path.dirname(__file__), "job_market.db")
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.sql")

DEFAULT_LEARNING_TASKS = [
    {
        "skill_name": "SQL",
        "prerequisite_name": "Relational Database Concepts",
        "practical_exercise": "Use SQL joins (INNER and LEFT) to combine customer and order tables, then calculate monthly sales grouped by city and product tier.",
        "free_resource_title": "SQLBolt - Interactive Lessons & Queries",
        "free_resource_url": "https://sqlbolt.com/"
    },
    {
        "skill_name": "Python",
        "prerequisite_name": "Basic Programming Logic",
        "practical_exercise": "Write a script using pandas to load a 10,000-row CSV file, clean null values, and generate summary statistics by category.",
        "free_resource_title": "Python for Everybody (PY4E)",
        "free_resource_url": "https://www.py4e.com/"
    },
    {
        "skill_name": "Excel",
        "prerequisite_name": "Spreadsheet Basics",
        "practical_exercise": "Build a multi-criteria INDEX/MATCH lookup and summarize regional revenue using PivotTables and slicers.",
        "free_resource_title": "Microsoft Support: Excel Video Training & Guides",
        "free_resource_url": "https://support.microsoft.com/en-us/excel"
    },
    {
        "skill_name": "Power BI",
        "prerequisite_name": "SQL & Data Modeling Basics",
        "practical_exercise": "Design a star-schema data model in Power BI Desktop and create a real-time KPI dashboard with DAX measures for Year-Over-Year growth.",
        "free_resource_title": "Microsoft Learn: Get Started with Power BI Desktop",
        "free_resource_url": "https://learn.microsoft.com/en-us/training/paths/model-data-power-bi/"
    },
    {
        "skill_name": "Tableau",
        "prerequisite_name": "Data Visualization Principles",
        "practical_exercise": "Connect to an open public dataset, create calculated fields, and build an interactive story with dual-axis geographical maps.",
        "free_resource_title": "Tableau Public Official How-To Training Videos",
        "free_resource_url": "https://public.tableau.com/app/learn/how-to-videos"
    },
    {
        "skill_name": "Statistics",
        "prerequisite_name": "High School Mathematics",
        "practical_exercise": "Compute mean, median, IQR, and conduct a two-sample hypothesis t-test to determine if a promotional discount significantly increased average order value.",
        "free_resource_title": "Khan Academy - Statistics and Probability",
        "free_resource_url": "https://www.khanacademy.org/math/statistics-probability"
    },
    {
        "skill_name": "Machine Learning",
        "prerequisite_name": "Python & Statistics",
        "practical_exercise": "Train a Random Forest classifier in scikit-learn to predict candidate shortlisting; evaluate precision, recall, and ROC-AUC curve.",
        "free_resource_title": "Fast.ai Practical Deep Learning for Coders",
        "free_resource_url": "https://course.fast.ai/"
    },
    {
        "skill_name": "Git",
        "prerequisite_name": "Command Line Interface Basics",
        "practical_exercise": "Initialize a git repository, create a feature branch, commit three data cleaning functions, resolve a simulated merge conflict, and push to GitHub.",
        "free_resource_title": "Git Immersion - Guided Tour",
        "free_resource_url": "https://gitimmersion.com/"
    },
    {
        "skill_name": "DAX",
        "prerequisite_name": "Power BI & Excel Formulas",
        "practical_exercise": "Write CALCULATE(), FILTER(), and time-intelligence measures (TOTALYTD and SAMEPERIODLASTYEAR) to compare quarterly sales trends.",
        "free_resource_title": "SQLBI - Introducing DAX Video Course",
        "free_resource_url": "https://www.sqlbi.com/guides/dax/"
    },
    {
        "skill_name": "Pandas",
        "prerequisite_name": "Python Fundamentals",
        "practical_exercise": "Perform groupby aggregations, melt and pivot table transformations on multi-index time-series financial data.",
        "free_resource_title": "Pandas Official 10 Minutes Guide",
        "free_resource_url": "https://pandas.pydata.org/docs/user_guide/10min.html"
    },
    {
        "skill_name": "Business Intelligence",
        "prerequisite_name": "SQL & Business Metrics",
        "practical_exercise": "Draft an executive dashboard wireframe defining CAC, LTV, churn rate, and operational efficiency metrics for a B2B SaaS startup.",
        "free_resource_title": "Microsoft Learn - Power BI & Business Intelligence",
        "free_resource_url": "https://learn.microsoft.com/en-us/training/powerplatform/power-bi"
    },
    {
        "skill_name": "AWS",
        "prerequisite_name": "Cloud Computing Fundamentals",
        "practical_exercise": "Set up an S3 bucket with lifecycle policies and trigger a simple AWS Lambda function on CSV upload to process data.",
        "free_resource_title": "AWS Skill Builder Free Digital Training",
        "free_resource_url": "https://explore.skillbuilder.aws/"
    },
    {
        "skill_name": "Docker",
        "prerequisite_name": "Linux Command Line",
        "practical_exercise": "Write a multi-stage Dockerfile for a FastAPI Python backend, build the image, and test running the container on port 8000.",
        "free_resource_title": "Docker Official Getting Started Guide",
        "free_resource_url": "https://docs.docker.com/get-started/"
    }
]

class DatabaseManager:
    """
    Unified database manager supporting:
    1. Neon Lakebase Postgres (Primary when DATABASE_URL is configured)
    2. SQLite WAL fallback (for standalone offline execution)
    """
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self.database_url = os.getenv("DATABASE_URL")
        self.use_neon = bool(self.database_url)
        self.engine_type = "Neon Lakebase Postgres" if self.use_neon else "SQLite"
        self._neon_lock = threading.Lock()
        self._neon_conn = None
        
        # Test connection with retry before falling back (keep warmed persistent socket)
        if self.use_neon:
            import time
            connected = False
            last_err = None
            for attempt in range(3):
                try:
                    con = self._get_neon_connection()
                    con.run("SELECT 1;")
                    self._neon_conn = con
                    connected = True
                    break
                except Exception as e:
                    last_err = e
                    time.sleep(1.0)
            if not connected:
                print(f"[DatabaseManager] Neon connection warning: {last_err}. Falling back to SQLite.")
                self.use_neon = False
                self.engine_type = "SQLite"

        if not self.use_neon:
            os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
            self.init_sqlite_schema()

    def _resolve_host_doh(self, hostname: str) -> List[str]:
        """Fallback DNS-over-HTTPS resolution if local ISP/router DNS refuses Neon queries."""
        if not hasattr(self, "_doh_cache"):
            self._doh_cache = {}
        if hostname in self._doh_cache and self._doh_cache[hostname]:
            return self._doh_cache[hostname]
        ips = []
        try:
            import requests
            r = requests.get(
                f"https://dns.google/resolve?name={hostname}&type=A",
                timeout=8
            )
            if r.status_code == 200:
                for ans in r.json().get("Answer", []):
                    if ans.get("type") == 1 and ans.get("data"):
                        ips.append(ans["data"])
        except Exception:
            pass
        if ips:
            self._doh_cache[hostname] = ips
        return ips

    def _get_neon_connection(self):
        import socket
        import pg8000.native
        url = self.database_url
        p = urllib.parse.urlparse(url)
        port = p.port or 5432
        ssl_ctx = ssl.create_default_context()
        try:
            return pg8000.native.Connection(
                user=p.username,
                password=p.password,
                host=p.hostname,
                port=port,
                database=p.path.lstrip("/"),
                ssl_context=ssl_ctx,
                timeout=30
            )
        except Exception as first_err:
            ips = self._resolve_host_doh(p.hostname)
            if not ips:
                raise first_err
            last_exc = first_err
            for ip in ips:
                try:
                    raw_sock = socket.create_connection((ip, port), timeout=25)
                    return pg8000.native.Connection(
                        user=p.username,
                        password=p.password,
                        host=p.hostname,
                        port=port,
                        database=p.path.lstrip("/"),
                        ssl_context=ssl_ctx,
                        timeout=30,
                        sock=raw_sock
                    )
                except Exception as e:
                    last_exc = e
            # Clear cache so next attempt re-resolves fresh A records
            if hasattr(self, "_doh_cache"):
                self._doh_cache.pop(p.hostname, None)
            raise last_exc

    def _get_active_neon_connection(self):
        # Must be called while holding self._neon_lock (pg8000 is not thread-safe across threads)
        if self._neon_conn is None:
            self._neon_conn = self._get_neon_connection()
        return self._neon_conn

    def _reset_neon_connection(self):
        # Must be called while holding self._neon_lock
        if self._neon_conn is not None:
            try:
                self._neon_conn.close()
            except Exception:
                pass
            self._neon_conn = None

    def get_connection(self):
        """Returns SQLite connection when operating in SQLite mode."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA cache_size = -64000;")
        return conn

    def init_sqlite_schema(self):
        """Initializes tables for SQLite fallback mode."""
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            ddl_script = f.read()
        
        with self.get_connection() as conn:
            self._migrate_columns(conn)
            conn.executescript(ddl_script)
            self._seed_learning_tasks(conn)
            conn.commit()

    def _migrate_columns(self, conn: sqlite3.Connection):
        has_jobs = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='job_postings'").fetchone()
        if has_jobs:
            existing_job_cols = {c[1] for c in conn.execute("PRAGMA table_info(job_postings)").fetchall()}
            needed_job_cols = {
                "application_url": "TEXT",
                "last_checked_date": "VARCHAR(20)",
                "status": "VARCHAR(20) DEFAULT 'active'",
                "work_mode": "VARCHAR(50) DEFAULT 'In-Office'",
                "experience_tier": "VARCHAR(50) DEFAULT 'Fresher / Entry'",
                "eligibility_degree": "VARCHAR(200)",
                "graduation_year": "VARCHAR(100)",
                "deadline": "VARCHAR(50)",
                "source_posting_id": "VARCHAR(100)"
            }
            for col, col_type in needed_job_cols.items():
                if col not in existing_job_cols:
                    conn.execute(f"ALTER TABLE job_postings ADD COLUMN {col} {col_type};")

    def _seed_learning_tasks(self, conn: sqlite3.Connection):
        conn.execute("""
        CREATE TABLE IF NOT EXISTS skill_learning_tasks (
            task_id INTEGER PRIMARY KEY AUTOINCREMENT,
            skill_name VARCHAR(100) UNIQUE NOT NULL,
            prerequisite_name VARCHAR(100),
            practical_exercise TEXT NOT NULL,
            free_resource_title VARCHAR(255),
            free_resource_url VARCHAR(500)
        );
        """)
        for item in DEFAULT_LEARNING_TASKS:
            conn.execute("""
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

    def _adapt_query_for_postgres(self, query: str, params: tuple = ()) -> (str, dict):
        """Converts ? placeholders to :p_0, :p_1 for pg8000 parameterized statements."""
        if not params:
            return query, {}
        parts = query.split("?")
        new_query = ""
        param_dict = {}
        for i, part in enumerate(parts[:-1]):
            key = f"p_{i}"
            new_query += part + f":{key}"
            param_dict[key] = params[i]
        new_query += parts[-1]
        return new_query, param_dict

    def execute_query(self, query: str, params: tuple = ()) -> pd.DataFrame:
        """Executes a parameterized SQL query and returns results as a pandas DataFrame."""
        if self.use_neon:
            with self._neon_lock:
                pg_query, pg_params = self._adapt_query_for_postgres(query, params)
                try:
                    con = self._get_active_neon_connection()
                    rows = con.run(pg_query, **pg_params)
                except Exception:
                    self._reset_neon_connection()
                    con = self._get_active_neon_connection()
                    rows = con.run(pg_query, **pg_params)
                cols = [c["name"] for c in con.columns] if con.columns else []
                return pd.DataFrame(rows, columns=cols)
        else:
            with self.get_connection() as conn:
                return pd.read_sql_query(query, conn, params=params)

    def execute_non_query(self, query: str, params: tuple = ()) -> int:
        """Executes INSERT/UPDATE/DELETE query with parameters."""
        if self.use_neon:
            with self._neon_lock:
                pg_query, pg_params = self._adapt_query_for_postgres(query, params)
                try:
                    con = self._get_active_neon_connection()
                    con.run(pg_query, **pg_params)
                except Exception:
                    self._reset_neon_connection()
                    con = self._get_active_neon_connection()
                    con.run(pg_query, **pg_params)
                return 1
        else:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)
                conn.commit()
                return cursor.rowcount

    def execute_many(self, query: str, params_list: List[tuple]) -> int:
        """Executes batch parameterized operations."""
        if not params_list:
            return 0
        if self.use_neon:
            with self._neon_lock:
                count = 0
                for params in params_list:
                    pg_query, pg_params = self._adapt_query_for_postgres(query, params)
                    try:
                        con = self._get_active_neon_connection()
                        con.run(pg_query, **pg_params)
                    except Exception:
                        self._reset_neon_connection()
                        con = self._get_active_neon_connection()
                        con.run(pg_query, **pg_params)
                    count += 1
                return count
        else:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.executemany(query, params_list)
                conn.commit()
                return cursor.rowcount

    def get_kpis(self) -> Dict[str, Any]:
        """Fetches high-level executive KPIs in one query directly from the active engine."""
        if self.use_neon:
            con = self._get_neon_connection()
            try:
                sql = """
                SELECT 
                    (SELECT COUNT(*) FROM job_postings WHERE status = 'active' OR status IS NULL) as total_jobs,
                    (SELECT COUNT(*) FROM companies) as total_companies,
                    (SELECT COUNT(*) FROM roles) as total_roles,
                    (SELECT COUNT(*) FROM skills) as total_skills,
                    (SELECT AVG(salary_avg_lpa) FROM job_postings WHERE salary_disclosed = 1 AND (status = 'active' OR status IS NULL)) as avg_salary;
                """
                res = con.run(sql)[0]
                return {
                    "engine": self.engine_type,
                    "total_jobs": res[0],
                    "total_companies": res[1],
                    "total_roles": res[2],
                    "total_skills": res[3],
                    "avg_salary_lpa": round(float(res[4] or 0.0), 1)
                }
            finally:
                con.close()
        else:
            with self.get_connection() as conn:
                cur = conn.cursor()
                total_jobs = cur.execute("SELECT COUNT(*) FROM job_postings WHERE status = 'active' OR status IS NULL").fetchone()[0]
                total_companies = cur.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
                total_roles = cur.execute("SELECT COUNT(*) FROM roles").fetchone()[0]
                total_skills = cur.execute("SELECT COUNT(*) FROM skills").fetchone()[0]
                avg_salary = cur.execute(
                    "SELECT AVG(salary_avg_lpa) FROM job_postings WHERE salary_disclosed = 1 AND (status = 'active' OR status IS NULL)"
                ).fetchone()[0] or 0.0
                
                return {
                    "engine": self.engine_type,
                    "total_jobs": total_jobs,
                    "total_companies": total_companies,
                    "total_roles": total_roles,
                    "total_skills": total_skills,
                    "avg_salary_lpa": round(avg_salary, 1)
                }

if __name__ == "__main__":
    db = DatabaseManager()
    print("DatabaseManager Engine:", db.engine_type)
    print("KPIs from Active Engine:")
    print(db.get_kpis())
