import os
import sys

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import json
from typing import List, Dict, Any, Optional
from database.db_manager import DatabaseManager
from analytics.market_analytics import MarketAnalytics
from etl.skill_extractor import TAXONOMY_PATH

class CareerRecommendationEngine:
    """
    Diagnostic & Prescriptive Career Guidance Engine.
    Computes objective skill match scores, identifies missing skills, and sequences
    a personalized learning roadmap paired with verified free educational resources,
    practical hands-on tasks, and saved-job empirical frequency.
    """
    def __init__(self, db_manager: DatabaseManager = None):
        self.db = db_manager or DatabaseManager()
        self.analytics = MarketAnalytics(self.db)
        self.taxonomy = self._load_taxonomy()
        self._benchmark_cache: Dict[str, List[Dict[str, Any]]] = {}
        self._all_benchmarks_warmed = False
        self._learning_task_cache: Dict[str, Dict[str, Any]] = {}

    def _load_taxonomy(self) -> Dict:
        with open(TAXONOMY_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    def _build_role_benchmark_list(self, role_name: str, demand_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        predefined = self.taxonomy.get("role_benchmarks", {}).get(role_name, {})
        core_predefined = set(predefined.get("core_skills", []))
        
        if not core_predefined:
            if role_name == "Data Analyst":
                core_predefined = {"SQL", "Python", "Excel", "Power BI", "Statistics"}
            elif role_name == "Business Intelligence Analyst":
                core_predefined = {"Power BI", "SQL", "Tableau", "DAX", "Excel"}
            elif role_name == "Python Developer":
                core_predefined = {"Python", "SQL", "Git", "FastAPI", "Docker"}
        
        required_skills = []
        seen_skills = set()
        
        for row in demand_rows[:12]:
            s_name = row["skill_name"]
            demand_pct = float(row["demand_pct"])
            if demand_pct >= 15.0 or s_name in core_predefined:
                required_skills.append({
                    "skill_name": s_name,
                    "category": row["category"],
                    "demand_pct": demand_pct,
                    "is_core": s_name in core_predefined
                })
                seen_skills.add(s_name)

        skills_meta = {s["canonical_name"]: s for s in self.taxonomy.get("skills", [])}
        for s_name in core_predefined:
            if s_name not in seen_skills and s_name in skills_meta:
                meta = skills_meta[s_name]
                required_skills.append({
                    "skill_name": s_name,
                    "category": meta.get("category", "General"),
                    "demand_pct": 30.0,
                    "is_core": True
                })
                seen_skills.add(s_name)

        return required_skills

    def _warm_all_role_benchmarks(self):
        if self._all_benchmarks_warmed:
            return
        totals_df = self.db.execute_query("""
            SELECT r.role_name, COUNT(j.job_id) AS slice_total
            FROM job_postings j
            JOIN roles r ON j.role_id = r.role_id
            WHERE (j.status = 'active' OR j.status IS NULL)
            GROUP BY r.role_name
        """)
        totals_map = dict(zip(totals_df["role_name"], totals_df["slice_total"]))

        skills_df = self.db.execute_query("""
            SELECT r.role_name, s.canonical_name AS skill_name, s.category, COUNT(DISTINCT j.job_id) AS postings_count
            FROM job_skills js
            JOIN skills s ON js.skill_id = s.skill_id
            JOIN job_postings j ON js.job_id = j.job_id
            JOIN roles r ON j.role_id = r.role_id
            WHERE (j.status = 'active' OR j.status IS NULL)
            GROUP BY r.role_name, s.canonical_name, s.category
            ORDER BY r.role_name, postings_count DESC
        """)
        grouped_rows: Dict[str, List[Dict[str, Any]]] = {}
        for _, row in skills_df.iterrows():
            r_name = row["role_name"]
            denom = float(totals_map.get(r_name, 0) or 1)
            grouped_rows.setdefault(r_name, []).append({
                "skill_name": row["skill_name"],
                "category": row["category"],
                "demand_pct": round(float(row["postings_count"]) * 100.0 / denom, 1)
            })

        for r_name in self.analytics.get_role_list():
            self._benchmark_cache[r_name] = self._build_role_benchmark_list(r_name, grouped_rows.get(r_name, []))
        self._all_benchmarks_warmed = True

    def get_role_benchmarks(self, role_name: str) -> List[Dict[str, Any]]:
        """
        Retrieves empirical skill demand for the role from the database,
        augmented with taxonomy metadata. Cached in memory for low-latency queries.
        """
        if role_name in self._benchmark_cache:
            return self._benchmark_cache[role_name]

        demand_df = self.analytics.get_skill_demand(role=role_name, top_n=12)
        demand_rows = demand_df.to_dict(orient="records") if not demand_df.empty else []
        required_skills = self._build_role_benchmark_list(role_name, demand_rows)
        self._benchmark_cache[role_name] = required_skills
        return required_skills

    def _warm_learning_tasks(self):
        if getattr(self, "_tasks_warmed", False):
            return
        df = self.db.execute_query(
            "SELECT skill_name, prerequisite_name, practical_exercise, free_resource_title, free_resource_url FROM skill_learning_tasks"
        )
        for _, row in df.iterrows():
            self._learning_task_cache[row["skill_name"]] = {
                "prerequisite": row["prerequisite_name"],
                "practical_exercise": row["practical_exercise"],
                "free_resource_title": row["free_resource_title"],
                "free_resource_url": row["free_resource_url"]
            }
        self._tasks_warmed = True

    def get_learning_task_details(self, skill_name: str) -> Dict[str, Any]:
        """Fetches practical exercise, prerequisites, and free resources from database."""
        self._warm_learning_tasks()
        if skill_name in self._learning_task_cache:
            return self._learning_task_cache[skill_name]
        res = {
            "prerequisite": "Basic Fundamentals",
            "practical_exercise": f"Build a practical hands-on mini-project demonstrating {skill_name} in a business portfolio context.",
            "free_resource_title": f"Official {skill_name} Documentation & Tutorials",
            "free_resource_url": "https://www.freecodecamp.org/"
        }
        self._learning_task_cache[skill_name] = res
        return res

    def evaluate_skill_gap(
        self,
        target_role: str,
        user_skills: List[str],
        mode: str = "core",
        saved_job_ids: Optional[List[str]] = None,
        location: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Calculates skill match percentage, partitions into matched and missing skills,
        and constructs a structured learning roadmap rooted in saved openings and empirical demand.
        """
        role_reqs = self.get_role_benchmarks(target_role)
        if mode == "core":
            role_reqs = [r for r in role_reqs if r.get("is_core", False)]
            if not role_reqs:
                role_reqs = self.get_role_benchmarks(target_role)[:5]

        required_names = [r["skill_name"] for r in role_reqs]
        user_skills_set = set(user_skills)
        matched_skills = []
        missing_skills = []

        # Inspect saved jobs if provided
        saved_counts = {}
        total_saved = len(saved_job_ids) if saved_job_ids else 0
        if saved_job_ids:
            placeholders = ",".join(["?"] * len(saved_job_ids))
            saved_sql = f"""
            SELECT s.canonical_name, COUNT(DISTINCT js.job_id) as freq
            FROM job_skills js
            JOIN skills s ON js.skill_id = s.skill_id
            WHERE js.job_id IN ({placeholders})
              AND (js.skill_type = 'Required' OR js.skill_type IS NULL)
            GROUP BY s.canonical_name
            """
            saved_df = self.db.execute_query(saved_sql, tuple(saved_job_ids))
            for _, r_saved in saved_df.iterrows():
                saved_counts[r_saved["canonical_name"]] = int(r_saved["freq"])

        skills_meta = {s["canonical_name"]: s for s in self.taxonomy.get("skills", [])}

        for req in role_reqs:
            s_name = req["skill_name"]
            meta = skills_meta.get(s_name, {})
            task_info = self.get_learning_task_details(s_name)

            saved_freq = saved_counts.get(s_name, 0)
            if total_saved > 0 and saved_freq > 0:
                why_appears = f"{s_name} is required in {saved_freq} of your {total_saved} saved startup openings."
            else:
                loc_txt = f" in {location}" if location and location != "All Locations" else ""
                why_appears = f"Required in {req['demand_pct']}% of advertised {target_role} openings{loc_txt}."

            skill_info = {
                "skill_name": s_name,
                "category": req["category"],
                "demand_pct": req["demand_pct"],
                "difficulty": meta.get("difficulty", "Intermediate"),
                "est_hours": meta.get("est_hours", 20),
                "prerequisites": [task_info["prerequisite"]] if task_info.get("prerequisite") else [],
                "free_resources": [{
                    "title": task_info["free_resource_title"],
                    "url": task_info["free_resource_url"],
                    "type": "Interactive Course"
                }],
                "practical_exercise": task_info["practical_exercise"],
                "why_appears": why_appears,
                "saved_job_frequency": saved_freq
            }

            if s_name in user_skills_set:
                matched_skills.append(skill_info)
            else:
                missing_skills.append(skill_info)

        total_req_count = len(required_names)
        matched_count = len(matched_skills)
        match_score_pct = round((matched_count / total_req_count * 100), 1) if total_req_count > 0 else 0.0

        # Prioritize missing skills:
        # 1. Frequency in student's saved jobs
        # 2. Prerequisite met or beginner
        # 3. Market demand percentage
        def sort_priority(item):
            saved_f = item.get("saved_job_frequency", 0)
            prereqs = item.get("prerequisites", [])
            unmet = 1 if (prereqs and prereqs[0] not in user_skills_set and prereqs[0] != "Basic Programming Logic" and prereqs[0] != "Relational Database Concepts") else 0
            return (-saved_f, unmet, -item["demand_pct"])

        prioritized_roadmap = sorted(missing_skills, key=sort_priority)
        total_learning_hours = sum(item["est_hours"] for item in prioritized_roadmap)

        return {
            "target_role": target_role,
            "mode": mode,
            "match_score_pct": match_score_pct,
            "total_required_skills": total_req_count,
            "matched_count": matched_count,
            "missing_count": len(missing_skills),
            "matched_skills": matched_skills,
            "missing_skills": missing_skills,
            "prioritized_roadmap": prioritized_roadmap,
            "total_learning_hours": total_learning_hours,
            "disclaimer": "Skill coverage measures alignment with advertised job requirements, not guaranteed hiring probability."
        }

    def compare_across_roles(self, user_skills: List[str]) -> List[Dict[str, Any]]:
        """
        Compares user's skillset across all benchmark roles to highlight
        alternative career paths and transferable competencies.
        """
        self._warm_all_role_benchmarks()
        all_roles = self.analytics.get_role_list()
        user_skills_set = set(user_skills)
        cross_comparison = []

        for role in all_roles:
            reqs = self.get_role_benchmarks(role)
            total = len(reqs)
            matched = sum(1 for r in reqs if r["skill_name"] in user_skills_set)
            score = round((matched / total * 100), 1) if total > 0 else 0.0
            
            cross_comparison.append({
                "role_name": role,
                "score_pct": score,
                "matched_count": matched,
                "total_required": total
            })

        return sorted(cross_comparison, key=lambda x: -x["score_pct"])

    def parse_resume(self, resume_text: str) -> Dict[str, Any]:
        """Extracts canonical skills from text using compiled alias regex dictionary."""
        from etl.skill_extractor import SkillExtractor
        extractor = SkillExtractor(TAXONOMY_PATH)
        matched_ids = extractor.extract_skills_from_text(resume_text)
        id_to_canonical = {s["skill_id"]: s["canonical_name"] for s in self.taxonomy.get("skills", [])}
        canonical_skills = sorted(list({id_to_canonical.get(sid, sid) for sid in matched_ids}))
        return {
            "extracted_skills": canonical_skills,
            "count": len(canonical_skills)
        }

    def estimate_salary_potential(self, target_role: str, user_skills: List[str]) -> Dict[str, Any]:
        """Estimates salary premium gained by acquiring target skills."""
        base_df = self.db.execute_query(
            "SELECT AVG(salary_avg_lpa) as avg_lpa FROM job_postings WHERE salary_disclosed = 1"
        )
        base_lpa = float(base_df.iloc[0]["avg_lpa"]) if not base_df.empty and base_df.iloc[0]["avg_lpa"] else 12.0
        
        eval_res = self.evaluate_skill_gap(target_role, user_skills, mode="core")
        coverage_factor = eval_res["match_score_pct"] / 100.0

        estimated_current = round(base_lpa * (0.65 + 0.35 * coverage_factor), 1)
        estimated_potential = round(base_lpa * 1.25, 1)

        premium_skills = []
        for missing in eval_res["missing_skills"]:
            premium_skills.append({
                "skill": missing["skill_name"],
                "est_incremental_lpa": round(0.8 + (missing["demand_pct"] / 30.0), 1),
                "demand_pct": missing["demand_pct"]
            })

        return {
            "target_role": target_role,
            "match_score_pct": eval_res["match_score_pct"],
            "estimated_current_lpa": estimated_current,
            "estimated_potential_lpa": estimated_potential,
            "premium_skills": premium_skills
        }
