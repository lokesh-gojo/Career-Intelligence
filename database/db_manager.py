import os
import sqlite3
import pandas as pd
from typing import Optional, Dict, Any, List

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
        "free_resource_title": "Excel Easy - Tutorials & Interactive Exercises",
        "free_resource_url": "https://www.excel-easy.com/"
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
        "free_resource_title": "Tableau Free Training Videos",
        "free_resource_url": "https://www.tableau.com/learn/training/20214"
    },
    {
        "skill_name": "Statistics",
        "prerequisite_name": "High School Mathematics",
        "practical_exercise": "Compute mean, median, IQR, and conduct a two-sample hypothesis t-test to determine if a promotional discount significantly increased average order value.",
        "free_resource_title": "OpenIntro Statistics (Free Textbook & Labs)",
        "free_resource_url": "https://www.openintro.org/book/os/"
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
        "free_resource_title": "Corporate Finance Institute - BI Fundamentals",
        "free_resource_url": "https://corporatefinanceinstitute.com/resources/data-science/business-intelligence-bi/"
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
    Manages database connections, schema initialization, migrations,
    and parameterized SQL operations.
    Supports SQLite locally with zero configuration and enables WAL mode.
    """
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self.init_schema()

    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        # Enable high-performance WAL mode & foreign keys in SQLite
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA cache_size = -64000;") # 64MB cache
        return conn

    def init_schema(self):
        """Initializes tables, ensures backwards-compatible schema migration, and seeds baseline tasks."""
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            ddl_script = f.read()
        
        with self.get_connection() as conn:
            # 1. First ensure core tables and missing columns exist before index creation
            self._migrate_columns(conn)
            # 2. Execute full DDL script for tables and indices
            conn.executescript(ddl_script)
            # 3. Seed learning tasks
            self._seed_learning_tasks(conn)
            conn.commit()

    def _migrate_columns(self, conn: sqlite3.Connection):
        """Adds missing columns dynamically to support schema evolution without data loss."""
        # Check if job_postings table exists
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

        # Check if job_skills table exists
        has_js = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='job_skills'").fetchone()
        if has_js:
            existing_js_cols = {c[1] for c in conn.execute("PRAGMA table_info(job_skills)").fetchall()}
            needed_js_cols = {
                "skill_type": "VARCHAR(20) DEFAULT 'Required'",
                "original_phrase": "VARCHAR(100)"
            }
            for col, col_type in needed_js_cols.items():
                if col not in existing_js_cols:
                    conn.execute(f"ALTER TABLE job_skills ADD COLUMN {col} {col_type};")

    def _seed_learning_tasks(self, conn: sqlite3.Connection):
        """Seeds practical learning tasks and exercises into skill_learning_tasks."""
        # Ensure table exists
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

    def execute_query(self, query: str, params: tuple = ()) -> pd.DataFrame:
        """Executes a parameterized SQL query and returns results as a pandas DataFrame."""
        with self.get_connection() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def execute_non_query(self, query: str, params: tuple = ()) -> int:
        """Executes INSERT/UPDATE/DELETE query with parameters."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return cursor.rowcount

    def execute_many(self, query: str, params_list: List[tuple]) -> int:
        """Executes batch parameterized operations."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany(query, params_list)
            conn.commit()
            return cursor.rowcount

    def get_kpis(self) -> Dict[str, Any]:
        """Fetches high-level executive KPIs in one sub-millisecond query."""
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
                "total_jobs": total_jobs,
                "total_companies": total_companies,
                "total_roles": total_roles,
                "total_skills": total_skills,
                "avg_salary_lpa": round(avg_salary, 1)
            }

if __name__ == "__main__":
    db = DatabaseManager()
    print("Database initialized & schema migrated successfully at:", DB_PATH)
    print("Current KPIs:", db.get_kpis())
