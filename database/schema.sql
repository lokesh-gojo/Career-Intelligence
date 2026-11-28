-- Job Market Intelligence System - Database Schema DDL
-- Compatible with PostgreSQL and SQLite

-- 1. Companies Table
CREATE TABLE IF NOT EXISTS companies (
    company_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(255) NOT NULL UNIQUE,
    industry VARCHAR(100)
);

-- 2. Standard Benchmark Job Roles
CREATE TABLE IF NOT EXISTS roles (
    role_id INTEGER PRIMARY KEY AUTOINCREMENT,
    role_name VARCHAR(150) NOT NULL UNIQUE,
    category VARCHAR(100)
);

-- 3. Skills Taxonomy Dictionary
CREATE TABLE IF NOT EXISTS skills (
    skill_id VARCHAR(50) PRIMARY KEY,
    canonical_name VARCHAR(100) NOT NULL UNIQUE,
    category VARCHAR(100),
    difficulty VARCHAR(50) DEFAULT 'Beginner',
    est_hours INTEGER DEFAULT 20,
    free_resources_json TEXT
);

-- 4. Core Job Postings Table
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

-- 5. Many-to-Many Bridge Table (Job Postings <-> Skills)
CREATE TABLE IF NOT EXISTS job_skills (
    job_id VARCHAR(50) REFERENCES job_postings(job_id) ON DELETE CASCADE,
    skill_id VARCHAR(50) REFERENCES skills(skill_id) ON DELETE CASCADE,
    skill_type VARCHAR(20) DEFAULT 'Required',
    original_phrase VARCHAR(100),
    PRIMARY KEY (job_id, skill_id)
);

-- 6. ETL Ingestion Audit and Validation Logs
CREATE TABLE IF NOT EXISTS etl_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id VARCHAR(100),
    timestamp VARCHAR(50),
    total_rows_read INTEGER,
    valid_rows_imported INTEGER,
    duplicates_dropped INTEGER,
    invalid_rows_logged INTEGER,
    status VARCHAR(50),
    details TEXT
);

-- 7. Student Applications & Lifecycle Tracking
CREATE TABLE IF NOT EXISTS student_applications (
    application_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id VARCHAR(100) DEFAULT 'student_default',
    job_id VARCHAR(50) REFERENCES job_postings(job_id) ON DELETE CASCADE,
    stage VARCHAR(50) DEFAULT 'Saved',
    notes TEXT,
    applied_date VARCHAR(50),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(student_id, job_id)
);

-- 8. Application Outbound Click Events
CREATE TABLE IF NOT EXISTS application_clicks (
    click_id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id VARCHAR(50) REFERENCES job_postings(job_id) ON DELETE CASCADE,
    clicked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    referrer VARCHAR(255)
);

-- 9. Employer Direct Startup Postings Submission & Review Queue
CREATE TABLE IF NOT EXISTS employer_submissions (
    submission_id INTEGER PRIMARY KEY AUTOINCREMENT,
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

-- 10. Prescriptive Learning Tasks and Exercises
CREATE TABLE IF NOT EXISTS skill_learning_tasks (
    task_id INTEGER PRIMARY KEY AUTOINCREMENT,
    skill_name VARCHAR(100) UNIQUE NOT NULL,
    prerequisite_name VARCHAR(100),
    practical_exercise TEXT NOT NULL,
    free_resource_title VARCHAR(255),
    free_resource_url VARCHAR(500)
);

-- Indices for high-performance sub-second queries
CREATE INDEX IF NOT EXISTS idx_jobs_role ON job_postings(role_id);
CREATE INDEX IF NOT EXISTS idx_jobs_location ON job_postings(location);
CREATE INDEX IF NOT EXISTS idx_jobs_company ON job_postings(company_id);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON job_postings(status);
CREATE INDEX IF NOT EXISTS idx_jobs_exp_tier ON job_postings(experience_tier);
CREATE INDEX IF NOT EXISTS idx_jobs_salary_disclosed ON job_postings(salary_disclosed);
CREATE INDEX IF NOT EXISTS idx_job_skills_skill ON job_skills(skill_id);
CREATE INDEX IF NOT EXISTS idx_job_skills_job ON job_skills(job_id);
CREATE INDEX IF NOT EXISTS idx_job_skills_type ON job_skills(skill_type);
CREATE INDEX IF NOT EXISTS idx_student_apps_stage ON student_applications(stage);
