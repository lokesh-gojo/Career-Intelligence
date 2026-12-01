import os
import re
import uuid
from datetime import datetime
import pandas as pd
import numpy as np

class DataCleaner:
    """
    Cleans, deduplicates, and standardizes raw job posting records.
    Logs audit metrics to guarantee data quality and integrity.
    Supports both real-time online feeds and Kaggle historical datasets.
    """
    def __init__(self, raw_csv_path: str = "data/raw/real_job_market_raw.csv"):
        # Default to genuine real-world dataset if available, fallback to raw CSV
        if not os.path.exists(raw_csv_path) and os.path.exists("data/raw/indian_tech_jobs_raw.csv"):
            raw_csv_path = "data/raw/indian_tech_jobs_raw.csv"
        self.raw_csv_path = raw_csv_path
        self.batch_id = f"REAL_BATCH_{uuid.uuid4().hex[:8].upper()}"

    def clean_and_validate(self) -> (pd.DataFrame, dict):
        if not os.path.exists(self.raw_csv_path):
            raise FileNotFoundError(f"Raw data file not found at: {self.raw_csv_path}")

        print(f"[{self.batch_id}] Loading raw data from: {self.raw_csv_path}")
        df = pd.read_csv(self.raw_csv_path)
        total_rows_read = len(df)

        # 1. Deduplication
        # Deduplicate on application_url when present, plus job_title, company_name, location, and posted_date
        initial_count = len(df)
        if "application_url" in df.columns:
            has_url = df["application_url"].notna() & (df["application_url"].astype(str).str.strip() != "")
            df_url = df[has_url].drop_duplicates(subset=["application_url"], keep="first")
            df_no_url = df[~has_url]
            df = pd.concat([df_url, df_no_url], ignore_index=True)

        dedup_subset = ["job_title", "company_name", "location", "posted_date"]
        df = df.drop_duplicates(subset=dedup_subset, keep="first")
        # Also ensure unique job_id
        df = df.drop_duplicates(subset=["job_id"], keep="first")
        duplicates_dropped = initial_count - len(df)

        # 2. Validation & Missing Values
        invalid_rows = 0

        # Mandatory fields: job_title, company_name
        valid_mask = df["job_title"].notna() & df["company_name"].notna()
        invalid_rows += int((~valid_mask).sum())
        df = df[valid_mask].copy()

        # Fill default locations, industries, and traceable metadata
        today_str = datetime.now().strftime("%Y-%m-%d")
        df["location"] = df["location"].fillna("Bengaluru").astype(str).str.strip()
        df["industry"] = df["industry"].fillna("IT & Software").astype(str).str.strip()
        df["job_description"] = df.get("job_description", pd.Series([""] * len(df))).fillna("").astype(str)
        df["application_url"] = df.get("application_url", pd.Series([""] * len(df))).fillna("").astype(str).str.strip()
        df["last_checked_date"] = df.get("last_checked_date", pd.Series([today_str] * len(df))).fillna(today_str).astype(str)
        df["status"] = df.get("status", pd.Series(["active"] * len(df))).fillna("active").astype(str)
        df["work_mode"] = df.get("work_mode", pd.Series(["In-Office"] * len(df))).fillna("In-Office").astype(str)
        df["experience_tier"] = df.get("experience_tier", pd.Series(["Fresher / Entry"] * len(df))).fillna("Fresher / Entry").astype(str)
        df["eligibility_degree"] = df.get("eligibility_degree", pd.Series(["B.E / B.Tech / B.Sc / Graduate"] * len(df))).fillna("B.E / B.Tech / B.Sc / Graduate").astype(str)
        df["graduation_year"] = df.get("graduation_year", pd.Series(["2024 - 2026 Batch"] * len(df))).fillna("2024 - 2026 Batch").astype(str)
        df["deadline"] = df.get("deadline", pd.Series(["2026-12-31"] * len(df))).fillna("2026-12-31").astype(str)
        df["source_posting_id"] = df.get("source_posting_id", df["job_id"]).fillna(df["job_id"]).astype(str)

        # Experience validation
        df["experience_min"] = pd.to_numeric(df["experience_min"], errors="coerce").fillna(0).astype(int)
        df["experience_max"] = pd.to_numeric(df["experience_max"], errors="coerce").fillna(df["experience_min"] + 2).astype(int)
        # Swap if min > max
        invalid_exp = df["experience_min"] > df["experience_max"]
        df.loc[invalid_exp, "experience_max"] = df.loc[invalid_exp, "experience_min"] + 2

        # 3. Salary Standardization (LPA)
        df["salary_disclosed"] = df["salary_disclosed"].astype(int)
        df["salary_min_lpa"] = pd.to_numeric(df["salary_min_lpa"], errors="coerce")
        df["salary_max_lpa"] = pd.to_numeric(df["salary_max_lpa"], errors="coerce")
        
        # Calculate Average Salary (LPA)
        df["salary_avg_lpa"] = np.where(
            df["salary_disclosed"] == 1,
            (df["salary_min_lpa"] + df["salary_max_lpa"]) / 2.0,
            np.nan
        )

        # 4. Standardize Role Titles
        # Normalize titles to canonical benchmark roles
        def map_benchmark_role(title: str, existing_standard: str) -> str:
            t = str(title).lower()
            if "data scientist" in t or "applied scientist" in t:
                return "Data Scientist"
            elif "machine learning" in t or "ml" in t or "ai" in t or "deep learning" in t:
                return "Machine Learning Engineer"
            elif "business intelligence" in t or "bi " in t or "tableau" in t or "power bi" in t:
                return "Business Intelligence Analyst"
            elif "data analyst" in t or "analytics" in t:
                return "Data Analyst"
            elif "data engineer" in t or "etl" in t or "big data" in t:
                return "Data Engineer"
            elif "full stack" in t:
                return "Full Stack Developer"
            elif "backend" in t:
                return "Backend Developer"
            elif existing_standard and str(existing_standard) != "nan":
                return str(existing_standard)
            return "Software Developer"

        df["standardized_role"] = [
            map_benchmark_role(t, s) for t, s in zip(df["job_title"], df.get("standardized_role", [""] * len(df)))
        ]

        # 5. Clean string fields
        df["job_title"] = df["job_title"].str.strip()
        df["company_name"] = df["company_name"].str.strip()
        df["posted_date"] = df["posted_date"].fillna(datetime.now().strftime("%Y-%m-%d"))

        audit_metrics = {
            "batch_id": self.batch_id,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_rows_read": total_rows_read,
            "valid_rows_imported": len(df),
            "duplicates_dropped": duplicates_dropped,
            "invalid_rows_logged": invalid_rows,
            "status": "SUCCESS"
        }

        print(f"[{self.batch_id}] Cleaning complete: {len(df)} valid records retained ({duplicates_dropped} duplicates eliminated).")
        return df, audit_metrics

if __name__ == "__main__":
    cleaner = DataCleaner()
    cleaned_df, metrics = cleaner.clean_and_validate()
    out_dir = "data/processed"
    os.makedirs(out_dir, exist_ok=True)
    cleaned_df.to_csv(os.path.join(out_dir, "indian_tech_jobs_cleaned.csv"), index=False)
    print("Audit metrics:", metrics)
