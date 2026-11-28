import os
import random
import csv
from datetime import datetime, timedelta

def generate_dataset(output_path="data/raw/indian_tech_jobs_raw.csv", target_records=25000):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    random.seed(42)

    companies_pool = [
        "Tata Consultancy Services (TCS)", "Infosys", "Wipro", "HCLTech", "Cognizant",
        "Accenture India", "Amazon India", "Flipkart", "Swiggy", "Zomato",
        "Razorpay", "PhonePe", "Paytm", "Capgemini", "Tech Mahindra",
        "L&T Technology Services", "Mindtree", "Oracle India", "Cisco Systems", "Intel India",
        "Microsoft India", "Google India", "IBM India", "Deloitte India", "EY India",
        "PwC India", "KPMG India", "JPMorgan Chase India", "Morgan Stanley India", "Goldman Sachs India",
        "PayU", "CRED", "Groww", "Zerodha", "PolicyBazaar",
        "Delhivery", "Meesho", "Ola Cabs", "Uber India", "Urban Company",
        "Reliance Jio", "Airtel X Labs", "Zoho Corporation", "Freshworks", "Postman",
        "BrowserStack", "InMobi", "HackerRank", "Hasura", "Chargebee"
    ]
    # Add generated tech startups to reach ~1,250 unique companies
    for i in range(1, 1201):
        companies_pool.append(f"TechVenture Labs {i}")

    locations = [
        "Bengaluru", "Bengaluru", "Bengaluru",  # Heavy weight
        "Hyderabad", "Hyderabad",
        "Pune", "Pune",
        "Chennai", "Chennai",
        "Delhi-NCR (Gurugram/Noida)", "Delhi-NCR (Gurugram/Noida)",
        "Mumbai", "Mumbai",
        "Kolkata", "Ahmedabad", "Remote"
    ]

    industries_weighted = (
        ["IT & Software"] * 42 +
        ["Data & Analytics"] * 24 +
        ["Finance & FinTech"] * 12 +
        ["Healthcare & HealthTech"] * 8 +
        ["E-Commerce & Retail"] * 14
    )

    role_templates = [
        {
            "category": "Data & Analytics",
            "benchmark": "Data Analyst",
            "titles": ["Data Analyst", "Junior Data Analyst", "Senior Data Analyst", "Business Data Analyst", "Operations Data Analyst", "Marketing Data Analyst"],
            "core": ["Python", "SQL", "Excel", "Power BI", "Statistics"],
            "optional": ["Tableau", "Pandas", "NumPy", "Data Warehousing", "R"],
            "sal_range": (4.5, 16.0)
        },
        {
            "category": "Data & Analytics",
            "benchmark": "Business Intelligence Analyst",
            "titles": ["Business Intelligence Analyst", "BI Developer", "Power BI Developer", "Tableau Specialist", "Senior BI Consultant"],
            "core": ["SQL", "Power BI", "Tableau", "Excel", "Data Warehousing"],
            "optional": ["Python", "Statistics", "AWS"],
            "sal_range": (5.0, 18.0)
        },
        {
            "category": "Data & Analytics",
            "benchmark": "Data Scientist",
            "titles": ["Data Scientist", "Associate Data Scientist", "Senior Data Scientist", "Lead Data Scientist", "Applied Scientist"],
            "core": ["Python", "SQL", "Statistics", "Machine Learning", "Pandas"],
            "optional": ["Deep Learning", "NumPy", "AWS", "Big Data / Spark", "Docker"],
            "sal_range": (7.0, 28.0)
        },
        {
            "category": "Data & Analytics",
            "benchmark": "Machine Learning Engineer",
            "titles": ["Machine Learning Engineer", "MLOps Engineer", "Senior ML Engineer", "AI/ML Developer", "Deep Learning Research Engineer"],
            "core": ["Python", "Machine Learning", "Deep Learning", "Docker", "AWS"],
            "optional": ["FastAPI", "SQL", "Git", "Big Data / Spark"],
            "sal_range": (8.5, 32.0)
        },
        {
            "category": "Data Engineering",
            "benchmark": "Data Engineer",
            "titles": ["Data Engineer", "Senior Data Engineer", "Big Data Engineer", "Cloud Data Pipeline Engineer", "ETL Developer"],
            "core": ["SQL", "Python", "Data Warehousing", "Big Data / Spark", "AWS"],
            "optional": ["Docker", "Git", "FastAPI", "Statistics"],
            "sal_range": (6.5, 26.0)
        },
        {
            "category": "Software Engineering",
            "benchmark": "Backend Developer",
            "titles": ["Backend Developer", "Python Backend Engineer", "Software Engineer - Backend", "Senior Backend Architect", "API Engineer"],
            "core": ["Python", "SQL", "FastAPI", "Git", "Docker"],
            "optional": ["AWS", "Data Warehousing", "Pandas"],
            "sal_range": (5.5, 24.0)
        },
        {
            "category": "Software Engineering",
            "benchmark": "Full Stack Developer",
            "titles": ["Full Stack Developer", "Full Stack Engineer (Python + React)", "Web Application Developer", "Lead Full Stack Architect"],
            "core": ["Python", "React", "SQL", "Git", "FastAPI"],
            "optional": ["Docker", "AWS", "Excel"],
            "sal_range": (6.0, 25.0)
        }
    ]

    skill_variations = {
        "Python": ["Python", "python3", "py", "Python scripting"],
        "SQL": ["SQL", "PostgreSQL", "MySQL", "T-SQL", "Relational Database"],
        "Excel": ["Excel", "Advanced Excel", "MS Excel", "VLOOKUP & Pivot Tables"],
        "Power BI": ["Power BI", "PowerBI", "DAX & Power BI", "Power-BI"],
        "Tableau": ["Tableau", "Tableau Desktop", "Tableau Server"],
        "Statistics": ["Statistics", "Statistical Analysis", "Probability & Hypothesis Testing"],
        "Pandas": ["Pandas", "Pandas DataFrame", "Data Wrangling with Pandas"],
        "NumPy": ["NumPy", "Numerical Python"],
        "Machine Learning": ["Machine Learning", "Scikit-Learn", "ML Algorithms", "Predictive Modeling"],
        "Deep Learning": ["Deep Learning", "PyTorch", "TensorFlow", "Neural Networks"],
        "R": ["R Language", "R Programming", "Tidyverse"],
        "Git": ["Git", "GitHub", "GitLab / CI-CD", "Version Control"],
        "AWS": ["AWS", "Amazon Web Services", "AWS Cloud", "EC2 & S3"],
        "Docker": ["Docker", "Containerization", "Docker Compose"],
        "FastAPI": ["FastAPI", "RESTful APIs", "API Development"],
        "React": ["React", "React.js", "Frontend React", "JavaScript / React"],
        "Big Data / Spark": ["Apache Spark", "PySpark", "Big Data Hadoop", "Databricks Spark"],
        "Data Warehousing": ["Data Warehousing", "Snowflake", "Google BigQuery", "ETL Pipelines"]
    }

    start_date = datetime.now() - timedelta(days=180)
    records = []

    print(f"Generating {target_records} realistic Indian Tech Job records...")
    for idx in range(1, target_records + 1):
        role_cfg = random.choice(role_templates)
        title = random.choice(role_cfg["titles"])
        company = random.choice(companies_pool)
        location = random.choice(locations)
        industry = random.choice(industries_weighted)

        # Experience
        exp_tier = random.choices(["0-2", "2-5", "5-8", "8+"], weights=[25, 45, 20, 10])[0]
        if exp_tier == "0-2":
            min_exp, max_exp = random.randint(0, 1), random.randint(1, 2)
            sal_mult = 0.8
        elif exp_tier == "2-5":
            min_exp, max_exp = random.randint(2, 3), random.randint(4, 5)
            sal_mult = 1.1
        elif exp_tier == "5-8":
            min_exp, max_exp = random.randint(5, 6), random.randint(7, 8)
            sal_mult = 1.6
        else:
            min_exp, max_exp = random.randint(8, 10), random.randint(11, 15)
            sal_mult = 2.2

        # Salary in LPA
        disclosed = random.random() < 0.72  # 72% disclosed
        if disclosed:
            base_min, base_max = role_cfg["sal_range"]
            s_min = round(base_min * sal_mult * random.uniform(0.9, 1.1), 1)
            s_max = round(s_min + random.uniform(2.5, 6.0), 1)
            salary_str = f"{s_min} - {s_max} LPA"
        else:
            s_min, s_max = None, None
            salary_str = "Not Disclosed"

        # Skills selection
        k_core = random.randint(3, len(role_cfg["core"]))
        selected_core = random.sample(role_cfg["core"], k_core)
        k_opt = random.randint(1, min(3, len(role_cfg["optional"])))
        selected_opt = random.sample(role_cfg["optional"], k_opt)
        all_skills = selected_core + selected_opt

        # Format skills raw
        skill_mentions = [random.choice(skill_variations[s]) for s in all_skills]
        random.shuffle(skill_mentions)
        raw_skills_str = ", ".join(skill_mentions)

        # Job Description snippet
        desc_text = (
            f"We are seeking a talented {title} to join our dynamic team at {company} in {location}. "
            f"The ideal candidate will have hands-on expertise in {', '.join(skill_mentions[:3])}. "
            f"Responsibilities include collaborating with cross-functional teams, architecting solutions, "
            f"and leveraging {skill_mentions[-1]} to achieve organizational goals. Experience required: {min_exp}-{max_exp} years."
        )

        p_date = (start_date + timedelta(days=random.randint(0, 180))).strftime("%Y-%m-%d")

        records.append({
            "job_id": f"IND_JOB_{idx:05d}",
            "job_title": title,
            "standardized_role": role_cfg["benchmark"],
            "company_name": company,
            "industry": industry,
            "location": location,
            "experience_range": f"{min_exp}-{max_exp} Yrs",
            "experience_min": min_exp,
            "experience_max": max_exp,
            "salary_raw": salary_str,
            "salary_min_lpa": s_min,
            "salary_max_lpa": s_max,
            "salary_disclosed": disclosed,
            "skills_raw": raw_skills_str,
            "job_description": desc_text,
            "posted_date": p_date,
            "source": "Kaggle Indian Tech Job Market / Portal Aggregations"
        })

    # Introduce ~3% duplicate records to validate ETL deduplication engine
    num_duplicates = int(target_records * 0.03)
    for _ in range(num_duplicates):
        orig = random.choice(records)
        dup = orig.copy()
        dup["job_id"] = f"IND_JOB_{len(records)+1:05d}"
        records.append(dup)

    # Write CSV
    fieldnames = list(records[0].keys())
    with open(output_path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    print(f"Successfully generated {len(records)} records (including duplicates) at: {output_path}")

if __name__ == "__main__":
    generate_dataset()
