import os
import sys

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import pandas as pd
import numpy as np
import math
import time
import threading
import copy
from decimal import Decimal
from typing import Dict, Any, Optional, List
from database.db_manager import DatabaseManager


def _clean_cell(v: Any) -> Any:
    """Normalizes pandas/numpy/Decimal NaN/Inf values into JSON-safe Python primitives."""
    if v is None:
        return None
    if isinstance(v, Decimal):
        if v.is_nan() or v.is_infinite():
            return None
        return float(v)
    if isinstance(v, (float, np.floating)):
        fv = float(v)
        return None if (math.isnan(fv) or math.isinf(fv)) else fv
    if isinstance(v, np.integer):
        return int(v)
    try:
        if pd.isna(v):
            return None
    except Exception:
        pass
    return v

class MarketAnalytics:
    """
    Executes high-performance SQL analytical queries for market intelligence.
    Covers descriptive, diagnostic, and salary distributions with sub-second execution.
    Supports startup-focused fresher filters, clickable skill drilldowns, and traceable job matching.
    """
    def __init__(self, db_manager: DatabaseManager = None):
        self.db = db_manager or DatabaseManager()
        self._cached_roles = None
        self._cached_locations = None
        self._cached_skills = None
        self._cached_sources = None
        self._ttl_cache: Dict[Any, Any] = {}
        self._cache_lock = threading.Lock()
        self._cache_ttl = 120.0

    def _cached_get(self, key: Any, loader):
        now = time.time()
        with self._cache_lock:
            entry = self._ttl_cache.get(key)
            if entry and (now - entry[0]) < self._cache_ttl:
                val = entry[1]
                return val.copy() if isinstance(val, pd.DataFrame) else copy.deepcopy(val)
        fresh = loader()
        with self._cache_lock:
            if len(self._ttl_cache) > 128:
                self._ttl_cache.clear()
            stored = fresh.copy() if isinstance(fresh, pd.DataFrame) else copy.deepcopy(fresh)
            self._ttl_cache[key] = (time.time(), stored)
        return fresh

    def invalidate_cache(self):
        self._cached_roles = None
        self._cached_locations = None
        self._cached_skills = None
        self._cached_sources = None
        with self._cache_lock:
            self._ttl_cache.clear()

    def get_role_list(self) -> List[str]:
        """Returns sorted list of all benchmark roles."""
        if self._cached_roles is None:
            df = self.db.execute_query("SELECT role_name FROM roles ORDER BY role_name")
            self._cached_roles = df["role_name"].tolist()
        return self._cached_roles

    def get_location_list(self) -> List[str]:
        """Returns sorted list of distinct job locations."""
        if self._cached_locations is None:
            df = self.db.execute_query("SELECT DISTINCT location FROM job_postings WHERE location IS NOT NULL ORDER BY location")
            self._cached_locations = df["location"].tolist()
        return self._cached_locations

    def get_all_skills_list(self) -> List[str]:
        """Returns list of canonical skills."""
        if self._cached_skills is None:
            df = self.db.execute_query("SELECT canonical_name FROM skills ORDER BY canonical_name")
            self._cached_skills = df["canonical_name"].tolist()
        return self._cached_skills

    def get_source_list(self) -> List[str]:
        """Returns distinct data source identifiers."""
        if self._cached_sources is None:
            df = self.db.execute_query("SELECT DISTINCT source FROM job_postings WHERE source IS NOT NULL ORDER BY source")
            self._cached_sources = df["source"].tolist()
        return self._cached_sources

    def get_filtered_kpis(self, role: Optional[str] = None, location: Optional[str] = None, source: Optional[str] = None) -> Dict[str, Any]:
        """Calculates dynamic KPIs based on active filters including data source."""
        cache_key = ("kpis", role or "", location or "", source or "")
        return self._cached_get(cache_key, lambda: self._fetch_filtered_kpis(role, location, source))

    def _fetch_filtered_kpis(self, role: Optional[str] = None, location: Optional[str] = None, source: Optional[str] = None) -> Dict[str, Any]:
        query = """
        SELECT 
            COUNT(j.job_id) AS total_jobs,
            COUNT(DISTINCT j.company_id) AS total_companies,
            COUNT(DISTINCT j.role_id) AS total_roles,
            AVG(CASE WHEN j.salary_disclosed = 1 THEN j.salary_avg_lpa END) AS avg_salary_lpa,
            SUM(CASE WHEN j.salary_disclosed = 1 THEN 1 ELSE 0 END) AS disclosed_salary_count
        FROM job_postings j
        LEFT JOIN roles r ON j.role_id = r.role_id
        WHERE (j.status = 'active' OR j.status IS NULL)
        """
        params = []
        if role and role != "All Roles":
            query += " AND r.role_name = ?"
            params.append(role)
        if location and location != "All Locations":
            query += " AND j.location = ?"
            params.append(location)
        if source and source != "All Sources (Real-World & Live)":
            query += " AND j.source = ?"
            params.append(source)

        df = self.db.execute_query(query, tuple(params))
        row = df.iloc[0]
        total_jobs = int(row["total_jobs"]) if pd.notna(row["total_jobs"]) else 0
        avg_sal = round(float(row["avg_salary_lpa"]), 1) if pd.notna(row["avg_salary_lpa"]) else 0.0
        disc_count = int(row["disclosed_salary_count"]) if pd.notna(row["disclosed_salary_count"]) else 0
        disc_rate = round((disc_count / total_jobs * 100), 1) if total_jobs > 0 else 0.0

        return {
            "total_jobs": total_jobs,
            "total_companies": int(row["total_companies"]) if pd.notna(row["total_companies"]) else 0,
            "total_roles": int(row["total_roles"]) if pd.notna(row["total_roles"]) else 0,
            "avg_salary_lpa": avg_sal,
            "disclosed_salary_count": disc_count,
            "salary_disclosure_rate_pct": disc_rate
        }

    def get_skill_demand(self, role: Optional[str] = None, location: Optional[str] = None, source: Optional[str] = None, top_n: int = 12) -> pd.DataFrame:
        """
        Calculates skill frequencies and demand percentage:
        (postings with skill / total postings in filter) * 100
        Includes the exact sample denominator so users see e.g. '18 of 30 openings (60%)'.
        """
        cache_key = ("skill_demand", role or "", location or "", source or "", top_n)
        return self._cached_get(cache_key, lambda: self._fetch_skill_demand(role, location, source, top_n))

    def _fetch_skill_demand(self, role: Optional[str] = None, location: Optional[str] = None, source: Optional[str] = None, top_n: int = 12) -> pd.DataFrame:
        count_query = """
        SELECT COUNT(j.job_id) AS slice_total
        FROM job_postings j
        LEFT JOIN roles r ON j.role_id = r.role_id
        WHERE (j.status = 'active' OR j.status IS NULL)
        """
        params = []
        if role and role != "All Roles":
            count_query += " AND r.role_name = ?"
            params.append(role)
        if location and location != "All Locations":
            count_query += " AND j.location = ?"
            params.append(location)
        if source and source != "All Sources (Real-World & Live)":
            count_query += " AND j.source = ?"
            params.append(source)

        slice_total = int(self.db.execute_query(count_query, tuple(params)).iloc[0]["slice_total"])
        if slice_total == 0:
            return pd.DataFrame(columns=["skill_name", "category", "postings_count", "demand_pct", "sample_total"])

        query = f"""
        SELECT 
            s.canonical_name AS skill_name,
            s.category,
            COUNT(DISTINCT j.job_id) AS postings_count,
            ROUND(COUNT(DISTINCT j.job_id) * 100.0 / ?, 1) AS demand_pct,
            ? AS sample_total
        FROM job_skills js
        JOIN skills s ON js.skill_id = s.skill_id
        JOIN job_postings j ON js.job_id = j.job_id
        LEFT JOIN roles r ON j.role_id = r.role_id
        WHERE (j.status = 'active' OR j.status IS NULL)
        """
        q_params = [slice_total, slice_total]
        if role and role != "All Roles":
            query += " AND r.role_name = ?"
            q_params.append(role)
        if location and location != "All Locations":
            query += " AND j.location = ?"
            q_params.append(location)
        if source and source != "All Sources (Real-World & Live)":
            query += " AND j.source = ?"
            q_params.append(source)

        query += """
        GROUP BY s.canonical_name, s.category
        ORDER BY postings_count DESC
        LIMIT ?
        """
        q_params.append(top_n)

        return self.db.execute_query(query, tuple(q_params))

    def get_skill_underlying_jobs(self, skill_name: str, role: Optional[str] = None, location: Optional[str] = None, source: Optional[str] = None, limit: int = 15) -> List[Dict[str, Any]]:
        """
        Drilldown: Returns the exact jobs behind a skill demand percentage so students can click
        a skill (like SQL) and immediately inspect and apply to those openings.
        """
        query = """
        SELECT 
            j.job_id,
            j.job_title,
            c.name as company_name,
            c.industry,
            r.role_name as standardized_role,
            j.location,
            j.work_mode,
            j.experience_tier,
            j.eligibility_degree,
            j.graduation_year,
            j.salary_min_lpa,
            j.salary_max_lpa,
            j.salary_avg_lpa,
            j.salary_disclosed,
            j.last_checked_date,
            j.application_url,
            j.source,
            js.skill_type,
            js.original_phrase
        FROM job_postings j
        JOIN companies c ON j.company_id = c.company_id
        LEFT JOIN roles r ON j.role_id = r.role_id
        JOIN job_skills js ON j.job_id = js.job_id
        JOIN skills s ON js.skill_id = s.skill_id
        WHERE (j.status = 'active' OR j.status IS NULL)
          AND s.canonical_name = ?
        """
        params = [skill_name]
        if role and role != "All Roles":
            query += " AND r.role_name = ?"
            params.append(role)
        if location and location != "All Locations":
            query += " AND j.location = ?"
            params.append(location)
        if source and source != "All Sources (Real-World & Live)":
            query += " AND j.source = ?"
            params.append(source)

        query += " ORDER BY CASE WHEN j.application_url IS NOT NULL AND j.application_url != '' THEN 0 ELSE 1 END, j.last_checked_date DESC, j.job_id DESC LIMIT ?"
        params.append(limit)

        df = self.db.execute_query(query, tuple(params))
        raw_records = df.to_dict(orient="records")
        return [
            {k: _clean_cell(v) for k, v in row.items()}
            for row in raw_records
        ]

    def get_industry_distribution(self, role: Optional[str] = None) -> pd.DataFrame:
        """Returns opportunities distribution by industry sector."""
        return self._cached_get(("industry", role or ""), lambda: self._fetch_industry_distribution(role))

    def _fetch_industry_distribution(self, role: Optional[str] = None) -> pd.DataFrame:
        query = """
        SELECT 
            c.industry,
            COUNT(j.job_id) as job_count,
            ROUND(COUNT(j.job_id) * 100.0 / (SELECT COUNT(*) FROM job_postings WHERE status = 'active' OR status IS NULL), 1) as share_pct
        FROM job_postings j
        JOIN companies c ON j.company_id = c.company_id
        LEFT JOIN roles r ON j.role_id = r.role_id
        WHERE (j.status = 'active' OR j.status IS NULL)
        """
        params = []
        if role and role != "All Roles":
            query += " AND r.role_name = ?"
            params.append(role)
        query += " GROUP BY c.industry ORDER BY job_count DESC"
        return self.db.execute_query(query, tuple(params))

    def get_location_distribution(self, role: Optional[str] = None) -> pd.DataFrame:
        """Returns geographic demand across Indian tech hubs."""
        return self._cached_get(("location", role or ""), lambda: self._fetch_location_distribution(role))

    def _fetch_location_distribution(self, role: Optional[str] = None) -> pd.DataFrame:
        query = """
        SELECT 
            j.location,
            COUNT(j.job_id) as job_count,
            ROUND(AVG(CASE WHEN j.salary_disclosed = 1 THEN j.salary_avg_lpa END), 1) as avg_salary_lpa
        FROM job_postings j
        LEFT JOIN roles r ON j.role_id = r.role_id
        WHERE (j.status = 'active' OR j.status IS NULL)
        """
        params = []
        if role and role != "All Roles":
            query += " AND r.role_name = ?"
            params.append(role)
        query += " GROUP BY j.location ORDER BY job_count DESC"
        return self.db.execute_query(query, tuple(params))

    def get_top_hiring_companies(self, role: Optional[str] = None, top_n: int = 10) -> pd.DataFrame:
        """Returns top employers by active openings."""
        return self._cached_get(("companies", role or "", top_n), lambda: self._fetch_top_hiring_companies(role, top_n))

    def _fetch_top_hiring_companies(self, role: Optional[str] = None, top_n: int = 10) -> pd.DataFrame:
        query = """
        SELECT 
            c.name as company_name,
            c.industry,
            COUNT(j.job_id) as open_roles,
            ROUND(AVG(CASE WHEN j.salary_disclosed = 1 THEN j.salary_avg_lpa END), 1) as avg_offered_salary_lpa
        FROM job_postings j
        JOIN companies c ON j.company_id = c.company_id
        LEFT JOIN roles r ON j.role_id = r.role_id
        WHERE (j.status = 'active' OR j.status IS NULL)
        """
        params = []
        if role and role != "All Roles":
            query += " AND r.role_name = ?"
            params.append(role)
        query += " GROUP BY c.name, c.industry ORDER BY open_roles DESC LIMIT ?"
        params.append(top_n)
        return self.db.execute_query(query, tuple(params))

    def get_salary_distribution(self, role: Optional[str] = None) -> pd.DataFrame:
        """Returns salary metrics across experience levels."""
        return self._cached_get(("salary", role or ""), lambda: self._fetch_salary_distribution(role))

    def _fetch_salary_distribution(self, role: Optional[str] = None) -> pd.DataFrame:
        query = """
        SELECT 
            CASE 
                WHEN experience_min = 0 THEN '0-2 Yrs (Entry)'
                WHEN experience_min <= 3 THEN '2-5 Yrs (Mid-Level)'
                WHEN experience_min <= 6 THEN '5-8 Yrs (Senior)'
                ELSE '8+ Yrs (Lead/Principal)'
            END as exp_tier,
            COUNT(*) as sample_size,
            ROUND(MIN(salary_min_lpa), 1) as min_lpa,
            ROUND(AVG(salary_avg_lpa), 1) as median_avg_lpa,
            ROUND(MAX(salary_max_lpa), 1) as max_lpa
        FROM job_postings j
        LEFT JOIN roles r ON j.role_id = r.role_id
        WHERE j.salary_disclosed = 1 AND (j.status = 'active' OR j.status IS NULL)
        """
        params = []
        if role and role != "All Roles":
            query += " AND r.role_name = ?"
            params.append(role)
        query += " GROUP BY exp_tier ORDER BY min_lpa ASC"
        return self.db.execute_query(query, tuple(params))

    def search_jobs(
        self,
        search_text: Optional[str] = None,
        role: Optional[str] = None,
        location: Optional[str] = None,
        source: Optional[str] = None,
        experience_tier: Optional[str] = None,
        status: Optional[str] = "active",
        user_skills: Optional[List[str]] = None,
        page: int = 1,
        page_size: int = 10
    ) -> Dict[str, Any]:
        """
        Searches job postings with freshers filters, classified skill breakdown,
        traceable apply URLs, check dates, and dynamic job-level skill match calculations.
        """
        offset = (page - 1) * page_size
        where_clauses = ["1=1"]
        params = []

        if status and status != "all":
            where_clauses.append("(j.status = ? OR j.status IS NULL)")
            params.append(status)

        if search_text and search_text.strip():
            kw = f"%{search_text.strip().lower()}%"
            where_clauses.append("(LOWER(j.job_title) LIKE ? OR LOWER(c.name) LIKE ? OR LOWER(j.job_description) LIKE ? OR LOWER(j.location) LIKE ?)")
            params.extend([kw, kw, kw, kw])
        if role and role != "All Roles":
            where_clauses.append("r.role_name = ?")
            params.append(role)
        if location and location != "All Locations":
            where_clauses.append("j.location = ?")
            params.append(location)
        if source and source != "All Sources (Real-World & Live)":
            where_clauses.append("j.source = ?")
            params.append(source)
        if experience_tier and experience_tier != "All Tiers":
            if experience_tier == "Fresher / Entry":
                where_clauses.append("(j.experience_tier = 'Fresher / Entry' OR j.experience_min = 0)")
            elif experience_tier == "Internship":
                where_clauses.append("(j.experience_tier = 'Internship' OR j.job_title LIKE '%Intern%')")
            else:
                where_clauses.append("j.experience_tier = ?")
                params.append(experience_tier)

        where_str = " AND ".join(where_clauses)

        # Count total matches
        count_sql = f"""
        SELECT COUNT(j.job_id) as total_count
        FROM job_postings j
        JOIN companies c ON j.company_id = c.company_id
        LEFT JOIN roles r ON j.role_id = r.role_id
        WHERE {where_str}
        """
        total_count = int(self.db.execute_query(count_sql, tuple(params)).iloc[0]["total_count"])

        # Fetch page results
        query_sql = f"""
        SELECT 
            j.job_id,
            j.job_title,
            c.name as company_name,
            c.industry,
            r.role_name as standardized_role,
            j.location,
            j.work_mode,
            j.experience_min,
            j.experience_max,
            j.experience_tier,
            j.eligibility_degree,
            j.graduation_year,
            j.deadline,
            j.salary_min_lpa,
            j.salary_max_lpa,
            j.salary_avg_lpa,
            j.salary_disclosed,
            SUBSTR(j.job_description, 1, 300) as description_snippet,
            j.posted_date,
            j.last_checked_date,
            j.status,
            j.application_url,
            j.source
        FROM job_postings j
        JOIN companies c ON j.company_id = c.company_id
        LEFT JOIN roles r ON j.role_id = r.role_id
        WHERE {where_str}
        ORDER BY CASE WHEN j.application_url IS NOT NULL AND j.application_url != '' THEN 0 ELSE 1 END,
                 CASE WHEN j.job_id LIKE 'ATS_%' OR j.job_id LIKE 'INTERNSHALA_%' OR j.job_id LIKE 'SUB_%' THEN 0 ELSE 1 END,
                 j.last_checked_date DESC, j.posted_date DESC, j.job_id DESC
        LIMIT ? OFFSET ?
        """
        page_params = params + [page_size, offset]
        df = self.db.execute_query(query_sql, tuple(page_params))

        # Attach classified skills for each job in page
        job_ids = df["job_id"].tolist()
        skills_map = {}
        if job_ids:
            placeholders = ",".join(["?"] * len(job_ids))
            skills_sql = f"""
            SELECT js.job_id, s.canonical_name, js.skill_type, js.original_phrase
            FROM job_skills js
            JOIN skills s ON js.skill_id = s.skill_id
            WHERE js.job_id IN ({placeholders})
            """
            skills_df = self.db.execute_query(skills_sql, tuple(job_ids))
            for _, r_skill in skills_df.iterrows():
                jid = r_skill["job_id"]
                stype = _clean_cell(r_skill["skill_type"]) or "Required"
                phrase = _clean_cell(r_skill["original_phrase"]) or r_skill["canonical_name"]
                skills_map.setdefault(jid, []).append({
                    "name": r_skill["canonical_name"],
                    "type": stype,
                    "phrase": phrase
                })

        raw_records = df.to_dict(orient="records")
        results = [
            {k: _clean_cell(v) for k, v in row.items()}
            for row in raw_records
        ]

        user_skills_set = set(user_skills) if user_skills else set()

        for r_item in results:
            jid = r_item["job_id"]
            job_skill_list = skills_map.get(jid, [])
            r_item["all_skills"] = [s["name"] for s in job_skill_list]
            r_item["required_skills"] = [s["name"] for s in job_skill_list if s["type"] == "Required"]
            r_item["preferred_skills"] = [s["name"] for s in job_skill_list if s["type"] == "Preferred"]
            r_item["mentioned_skills"] = [s["name"] for s in job_skill_list if s["type"] == "Mentioned"]
            r_item["detailed_skills"] = job_skill_list

            # Fallback for older Kaggle/Glassdoor records without explicit skill_type
            if not r_item["required_skills"] and job_skill_list:
                r_item["mentioned_skills"] = [s["name"] for s in job_skill_list]

            # Compute Job-level skill match
            req_set = set(r_item["required_skills"])
            pref_set = set(r_item["preferred_skills"])

            if user_skills_set and len(req_set) > 0:
                matched_req = list(req_set.intersection(user_skills_set))
                missing_req = list(req_set.difference(user_skills_set))
                matched_pref = list(pref_set.intersection(user_skills_set))
                missing_pref = list(pref_set.difference(user_skills_set))
                match_pct = round(len(matched_req) / len(req_set) * 100, 1)

                r_item["job_match"] = {
                    "has_required_skills": True,
                    "total_required": len(req_set),
                    "matched_required_count": len(matched_req),
                    "match_pct": match_pct,
                    "matched_required": matched_req,
                    "missing_required": missing_req,
                    "matched_preferred": matched_pref,
                    "missing_preferred": missing_pref,
                    "badge_label": f"You match {len(matched_req)} of {len(req_set)} required skills ({int(match_pct)}%)"
                }
            elif len(req_set) == 0:
                r_item["job_match"] = {
                    "has_required_skills": False,
                    "match_pct": None,
                    "badge_label": "Required skills unavailable"
                }
            else:
                r_item["job_match"] = {
                    "has_required_skills": True,
                    "total_required": len(req_set),
                    "match_pct": None,
                    "badge_label": f"{len(req_set)} required skills specified"
                }

        return {
            "total": total_count,
            "page": page,
            "page_size": page_size,
            "total_pages": (total_count + page_size - 1) // page_size if page_size else 1,
            "jobs": results
        }

    def get_placement_demand_report(self, role: Optional[str] = None, location: Optional[str] = None) -> Dict[str, Any]:
        """
        Generates structured placement officer report analyzing recurring skills
        across startup employers with direct application and source URLs.
        """
        kpis = self.get_filtered_kpis(role=role, location=location)
        skill_df = self.get_skill_demand(role=role, location=location, top_n=15)
        
        # Sample of underlying job openings with URLs for CSV export
        query = """
        SELECT 
            j.job_id,
            j.job_title,
            c.name as company_name,
            c.industry,
            r.role_name,
            j.location,
            j.work_mode,
            j.experience_tier,
            j.eligibility_degree,
            j.graduation_year,
            j.salary_avg_lpa,
            j.last_checked_date,
            j.application_url,
            j.source
        FROM job_postings j
        JOIN companies c ON j.company_id = c.company_id
        LEFT JOIN roles r ON j.role_id = r.role_id
        WHERE (j.status = 'active' OR j.status IS NULL)
        """
        params = []
        if role and role != "All Roles":
            query += " AND r.role_name = ?"
            params.append(role)
        if location and location != "All Locations":
            query += " AND j.location = ?"
            params.append(location)
        query += " ORDER BY CASE WHEN j.application_url IS NOT NULL AND j.application_url != '' THEN 0 ELSE 1 END, j.last_checked_date DESC, j.job_id DESC LIMIT 100"

        openings_df = self.db.execute_query(query, tuple(params))
        raw_openings = openings_df.to_dict(orient="records")
        clean_openings = [{k: _clean_cell(v) for k, v in row.items()} for row in raw_openings]
        raw_skills = skill_df.to_dict(orient="records")
        clean_skills = [{k: _clean_cell(v) for k, v in row.items()} for row in raw_skills]

        return {
            "total_active_openings": kpis["total_jobs"],
            "total_employers": kpis["total_companies"],
            "avg_salary_lpa": kpis["avg_salary_lpa"],
            "skill_demand": clean_skills,
            "openings": clean_openings
        }
