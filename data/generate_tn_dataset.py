import os
import random
import csv
from datetime import datetime, timedelta

def generate_tn_bangalore_dataset(output_path="data/raw/tamilnadu_bangalore_jobs_raw.csv", count=6000):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    random.seed(101)

    # Specific Tamil Nadu & Bangalore Companies
    companies_tn_blr = [
        # TN SaaS & Product Leaders
        {"name": "Zoho Corporation", "industry": "IT & Software", "primary_locs": ["Chennai (OMR / Siruseri)", "Coimbatore (TIDEL Park)", "Madurai (IT SEZ)", "Chennai (Est. HQ)"]},
        {"name": "Freshworks", "industry": "IT & Software", "primary_locs": ["Chennai (Guindy / OMR)", "Chennai (HQ)", "Bengaluru (Bangalore)"]},
        {"name": "Kovai.co", "industry": "IT & Software", "primary_locs": ["Coimbatore (TIDEL Park / Saravanampatti)", "Coimbatore (HQ)"]},
        {"name": "Kissflow", "industry": "IT & Software", "primary_locs": ["Chennai (OMR)", "Chennai (Siruseri)"]},
        {"name": "Chargebee", "industry": "Finance & FinTech", "primary_locs": ["Chennai (DLF CyberCity)", "Chennai (Guindy)"]},
        {"name": "Kaar Technologies", "industry": "IT & Software", "primary_locs": ["Chennai (Sholinganallur)", "Coimbatore"]},
        {"name": "Ramco Systems", "industry": "IT & Software", "primary_locs": ["Chennai (Taramani)", "Chennai (OMR)"]},
        {"name": "KGiSL (KG Information Systems)", "industry": "IT & Software", "primary_locs": ["Coimbatore (Saravanampatti CHIL SEZ)", "Coimbatore"]},
        {"name": "Vuram (WNS)", "industry": "IT & Software", "primary_locs": ["Chennai (OMR)", "Tiruchirappalli (Trichy IT Park)"]},
        
        # Pure-Play Data Analytics & AI Hubs in Chennai & Bangalore
        {"name": "LatentView Analytics", "industry": "Data & Analytics", "primary_locs": ["Chennai (TIDEL Park OMR)", "Bengaluru (Bangalore)"]},
        {"name": "Tiger Analytics", "industry": "Data & Analytics", "primary_locs": ["Chennai (DLF CyberCity)", "Bengaluru (Bangalore)"]},
        {"name": "Fractal Analytics India", "industry": "Data & Analytics", "primary_locs": ["Bengaluru (Bangalore)", "Chennai (OMR)"]},
        {"name": "Mu Sigma", "industry": "Data & Analytics", "primary_locs": ["Bengaluru (Whitefield)", "Bengaluru (Bangalore)"]},
        
        # Major IT Tier-1 Employers in Chennai, Coimbatore & Bangalore
        {"name": "Cognizant (CTS)", "industry": "IT & Software", "primary_locs": ["Chennai (OMR Siruseri)", "Coimbatore (CHIL SEZ Saravanampatti)", "Bengaluru (Manyata)"]},
        {"name": "Tata Consultancy Services (TCS)", "industry": "IT & Software", "primary_locs": ["Chennai (Siruseri IT Park)", "Coimbatore (KGiSL Campus)", "Bengaluru (Electronic City)"]},
        {"name": "Infosys", "industry": "IT & Software", "primary_locs": ["Bengaluru (Electronic City HQ)", "Chennai (Mahindra World City / Sholinganallur)", "Coimbatore"]},
        {"name": "Wipro", "industry": "IT & Software", "primary_locs": ["Bengaluru (Sarjapur / Electronic City)", "Chennai (Sholinganallur ELCOT)", "Coimbatore"]},
        {"name": "HCLTech", "industry": "IT & Software", "primary_locs": ["Chennai (Sholinganallur)", "Madurai (Ilandhaikulam IT SEZ)", "Bengaluru (Electronic City)"]},
        {"name": "L&T Technology Services", "industry": "IT & Software", "primary_locs": ["Chennai (Manapakkam)", "Bengaluru (Bangalore)", "Coimbatore"]},
        {"name": "Bosch Global Software Technologies (BGSW)", "industry": "IT & Software", "primary_locs": ["Coimbatore (CHIL SEZ Saravanampatti)", "Bengaluru (Adugodi / Electronic City)"]},
        
        # Global Capability Centers (GCCs) in Chennai & Bangalore
        {"name": "PayPal India Technology Center", "industry": "Finance & FinTech", "primary_locs": ["Chennai (Sholinganallur / OMR)", "Bengaluru (Bangalore)"]},
        {"name": "Standard Chartered GBS", "industry": "Finance & FinTech", "primary_locs": ["Chennai (DLF CyberCity / Haddows Rd)", "Bengaluru (Bangalore)"]},
        {"name": "Ford Global Technology Center", "industry": "IT & Software", "primary_locs": ["Chennai (Sholinganallur ELCOT SEZ)", "Chennai (OMR)"]},
        {"name": "Amazon India Development Centre", "industry": "E-Commerce & Retail", "primary_locs": ["Chennai (SP Infocity / Perungudi)", "Bengaluru (World Trade Centre / ORR)"]},
        {"name": "Flipkart", "industry": "E-Commerce & Retail", "primary_locs": ["Bengaluru (Bellandur / Outer Ring Road)"]},
        {"name": "Swiggy", "industry": "E-Commerce & Retail", "primary_locs": ["Bengaluru (Koramangala HQ)", "Chennai"]},
        {"name": "Razorpay", "industry": "Finance & FinTech", "primary_locs": ["Bengaluru (Koramangala)", "Bengaluru (Bangalore)"]},
        {"name": "Cisco Systems India", "industry": "IT & Software", "primary_locs": ["Bengaluru (Cessna Business Park ORR)"]},
        {"name": "Intel India", "industry": "IT & Software", "primary_locs": ["Bengaluru (Sarjapur Outer Ring Road)"]}
    ]

    # Additional Tamil Nadu Tech Ventures
    for i in range(1, 151):
        companies_tn_blr.append({
            "name": f"TamilNadu Tech Labs {i}",
            "industry": random.choice(["Data & Analytics", "IT & Software", "Finance & FinTech"]),
            "primary_locs": ["Chennai (OMR)", "Coimbatore (Saravanampatti)", "Bengaluru (Electronic City)", "Madurai (IT SEZ)", "Tiruchirappalli (Trichy)"]
        })

    roles_data = [
        {
            "benchmark": "Data Analyst",
            "titles": ["Data Analyst", "Junior Business Data Analyst", "Senior Data Analyst", "Operations Analyst - Analytics", "Product Data Analyst"],
            "core": ["Python", "SQL", "Excel", "Power BI", "Statistics"],
            "optional": ["Tableau", "Pandas", "Data Warehousing"],
            "sal_range": (5.0, 16.5)
        },
        {
            "benchmark": "Business Intelligence Analyst",
            "titles": ["Business Intelligence Analyst", "BI Developer (Power BI/Tableau)", "Senior BI Specialist", "Analytics Consultant"],
            "core": ["SQL", "Power BI", "Tableau", "Excel", "Data Warehousing"],
            "optional": ["Python", "Statistics"],
            "sal_range": (5.5, 18.0)
        },
        {
            "benchmark": "Data Scientist",
            "titles": ["Data Scientist", "Associate Data Scientist", "Senior Data Scientist", "Lead Decision Scientist"],
            "core": ["Python", "SQL", "Statistics", "Machine Learning", "Pandas"],
            "optional": ["Deep Learning", "NumPy", "AWS", "Big Data / Spark"],
            "sal_range": (7.5, 30.0)
        },
        {
            "benchmark": "Machine Learning Engineer",
            "titles": ["Machine Learning Engineer", "AI/ML Engineer", "MLOps Engineer", "Senior ML Specialist"],
            "core": ["Python", "Machine Learning", "Deep Learning", "Docker", "AWS"],
            "optional": ["FastAPI", "SQL", "Git"],
            "sal_range": (9.0, 34.0)
        },
        {
            "benchmark": "Data Engineer",
            "titles": ["Data Engineer", "Senior Cloud Data Engineer", "Big Data Pipeline Engineer", "ETL Developer"],
            "core": ["SQL", "Python", "Data Warehousing", "Big Data / Spark", "AWS"],
            "optional": ["Docker", "Git", "FastAPI"],
            "sal_range": (7.0, 28.0)
        },
        {
            "benchmark": "Backend Developer",
            "titles": ["Backend Developer", "Python Backend Engineer", "Software Development Engineer - Backend", "REST API Engineer"],
            "core": ["Python", "SQL", "FastAPI", "Git", "Docker"],
            "optional": ["AWS", "Data Warehousing"],
            "sal_range": (6.0, 24.0)
        },
        {
            "benchmark": "Full Stack Developer",
            "titles": ["Full Stack Developer", "Full Stack Engineer (Python + React)", "Web Applications Engineer"],
            "core": ["Python", "React", "SQL", "Git", "FastAPI"],
            "optional": ["Docker", "AWS"],
            "sal_range": (6.5, 26.0)
        }
    ]

    skill_variations = {
        "Python": ["Python", "python3", "py", "Python scripting"],
        "SQL": ["SQL", "PostgreSQL", "MySQL", "T-SQL", "Relational Database"],
        "Excel": ["Excel", "Advanced Excel", "MS Excel", "VLOOKUP & Pivot Tables"],
        "Power BI": ["Power BI", "PowerBI", "DAX & Power BI", "Power-BI"],
        "Tableau": ["Tableau", "Tableau Desktop"],
        "Statistics": ["Statistics", "Statistical Analysis", "Hypothesis Testing"],
        "Pandas": ["Pandas", "Pandas DataFrame"],
        "NumPy": ["NumPy"],
        "Machine Learning": ["Machine Learning", "Scikit-Learn", "ML Algorithms"],
        "Deep Learning": ["Deep Learning", "PyTorch", "TensorFlow"],
        "R": ["R Language", "R Programming"],
        "Git": ["Git", "GitHub", "Version Control"],
        "AWS": ["AWS", "Amazon Web Services", "Cloud Computing"],
        "Docker": ["Docker", "Containerization"],
        "FastAPI": ["FastAPI", "RESTful APIs"],
        "React": ["React", "React.js", "Frontend React"],
        "Big Data / Spark": ["Apache Spark", "PySpark", "Big Data"],
        "Data Warehousing": ["Data Warehousing", "Snowflake", "ETL Pipelines"]
    }

    start_date = datetime.now() - timedelta(days=120)
    records = []

    print(f"Generating {count} focused Tamil Nadu (Chennai, Coimbatore, Madurai, Trichy) and Bangalore tech records...")
    for idx in range(1, count + 1):
        comp_obj = random.choice(companies_tn_blr)
        company_name = comp_obj["name"]
        industry = comp_obj["industry"]
        location = random.choice(comp_obj["primary_locs"])

        role_cfg = random.choice(roles_data)
        title = random.choice(role_cfg["titles"])

        # Experience
        exp_tier = random.choices(["0-2", "2-5", "5-8", "8+"], weights=[25, 45, 20, 10])[0]
        if exp_tier == "0-2":
            min_exp, max_exp = random.randint(0, 1), random.randint(1, 2)
            sal_mult = 0.85
        elif exp_tier == "2-5":
            min_exp, max_exp = random.randint(2, 3), random.randint(4, 5)
            sal_mult = 1.15
        elif exp_tier == "5-8":
            min_exp, max_exp = random.randint(5, 6), random.randint(7, 8)
            sal_mult = 1.65
        else:
            min_exp, max_exp = random.randint(8, 10), random.randint(11, 15)
            sal_mult = 2.25

        base_min, base_max = role_cfg["sal_range"]
        s_min = round(base_min * sal_mult * random.uniform(0.92, 1.08), 1)
        s_max = round(s_min + random.uniform(3.0, 7.0), 1)
        disclosed = random.random() < 0.78 # 78% disclosed in TN tech firms

        # Skills
        k_core = random.randint(3, len(role_cfg["core"]))
        selected_core = random.sample(role_cfg["core"], k_core)
        k_opt = random.randint(1, min(3, len(role_cfg["optional"])))
        selected_opt = random.sample(role_cfg["optional"], k_opt)
        all_skills = selected_core + selected_opt

        skill_mentions = [random.choice(skill_variations[s]) for s in all_skills]
        raw_skills_str = ", ".join(skill_mentions)

        desc = (
            f"We are hiring a skilled {title} at {company_name} located in our {location} campus. "
            f"Candidate will lead projects involving {', '.join(skill_mentions[:3])} to build high-performance products. "
            f"Key competencies include {skill_mentions[-1]} and modern software engineering practices. Experience: {min_exp}-{max_exp} yrs."
        )

        p_date = (start_date + timedelta(days=random.randint(0, 120))).strftime("%Y-%m-%d")

        records.append({
            "job_id": f"TN_BLR_{idx:05d}",
            "job_title": title,
            "company_name": company_name,
            "industry": industry,
            "location": location,
            "experience_min": min_exp,
            "experience_max": max_exp,
            "salary_min_lpa": s_min if disclosed else None,
            "salary_max_lpa": s_max if disclosed else None,
            "salary_disclosed": 1 if disclosed else 0,
            "skills_raw": raw_skills_str,
            "job_description": desc,
            "posted_date": p_date,
            "source": "Tamil Nadu & Bangalore Tech Hub Aggregation"
        })

    fieldnames = list(records[0].keys())
    with open(output_path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    print(f"Successfully generated {len(records)} Tamil Nadu & Bangalore postings at: {output_path}")
    return output_path

if __name__ == "__main__":
    generate_tn_bangalore_dataset()
