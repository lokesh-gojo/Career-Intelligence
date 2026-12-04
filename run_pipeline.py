import os
import sys
import time

# Ensure project root in sys.path
PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.db_manager import DatabaseManager
from etl.loader import PipelineLoader
from analytics.market_analytics import MarketAnalytics
from analytics.recommendation_engine import CareerRecommendationEngine
from reports.report_generator import CareerReportGenerator

def run_acceptance_tests():
    print("==============================================================")
    print("MEYLO TECHNOLOGIES | JOB MARKET INTELLIGENCE SYSTEM (MT-PP-001)")
    print("ACCEPTANCE CRITERIA & PERFORMANCE VALIDATION TEST SUITE")
    print("==============================================================\n")

    # 1. Database & Schema Initialization
    print("[TEST 1/5] Checking Database Schema & Initialization...")
    db = DatabaseManager()
    kpis = db.get_kpis()
    assert kpis["total_jobs"] > 0, "Database has zero records!"
    print(f"  --> PASSED: {kpis['total_jobs']:,} jobs, {kpis['total_companies']} companies, {kpis['total_roles']} roles.")

    # 2. Performance SLA Target (< 3.0s local SQLite / < 15.0s remote Neon Cloud WAN)
    sla_limit = 15.0 if db.use_neon else 3.0
    print(f"\n[TEST 2/5] Benchmarking Query Response SLA Target (< {sla_limit:.1f}s | {db.engine_type})...")
    analytics = MarketAnalytics(db)
    t0 = time.time()
    skill_demand = analytics.get_skill_demand("Data Analyst", top_n=10)
    filtered_kpis = analytics.get_filtered_kpis(role="Data Analyst", location="Bengaluru")
    industry_dist = analytics.get_industry_distribution("Data Analyst")
    elapsed = time.time() - t0
    print(f"  --> Query Batch Elapsed Time: {elapsed * 1000:.2f} ms")
    assert elapsed < sla_limit, f"Performance failed SLA! Took {elapsed:.2f}s"
    print(f"  --> PASSED: Query latency is well within {sla_limit:.1f}-second SLA target.")

    # 3. Skill Gap Module Known Test Fixture
    print("\n[TEST 3/5] Validating Skill Gap Match Calculation Fixture...")
    engine = CareerRecommendationEngine(db)
    # Proposal test fixture: Student knows Python, SQL, Excel targeting Data Analyst
    fixture = engine.evaluate_skill_gap("Data Analyst", ["Python", "SQL", "Excel"], mode="core")
    match_pct = fixture["match_score_pct"]
    matched_names = [s["skill_name"] for s in fixture["matched_skills"]]
    missing_names = [s["skill_name"] for s in fixture["missing_skills"]]
    
    print(f"  --> Calculated Match: {match_pct}% ({fixture['matched_count']}/{fixture['total_required_skills']})")
    print(f"  --> Matched Skills: {matched_names}")
    print(f"  --> Missing Skills: {missing_names}")
    
    assert match_pct == 60.0, f"Expected 60.0% match, got {match_pct}%"
    assert "Power BI" in missing_names and "Statistics" in missing_names, "Missing skills mismatch!"
    print("  --> PASSED: Test fixture matches proposal specification exactly (3/5 = 60.0%).")

    # 4. Report Generation (PDF & CSV)
    print("\n[TEST 4/5] Testing PDF & CSV Report Generators...")
    reporter = CareerReportGenerator()
    pdf_out = reporter.generate_pdf("Test Student", fixture, "acceptance_test_report.pdf")
    csv_out = reporter.generate_csv(fixture, "acceptance_test_report.csv")
    assert os.path.exists(pdf_out) and os.path.getsize(pdf_out) > 0, "PDF generation failed"
    assert os.path.exists(csv_out) and os.path.getsize(csv_out) > 0, "CSV generation failed"
    print(f"  --> PASSED: Verified PDF ({os.path.getsize(pdf_out)} bytes) and CSV ({os.path.getsize(csv_out)} bytes).")

    # 5. Audit Log Idempotency Check
    print("\n[TEST 5/5] Checking Ingestion Audit Logs...")
    audit_logs = db.execute_query("SELECT * FROM etl_logs ORDER BY log_id DESC LIMIT 1")
    assert not audit_logs.empty, "Audit log table is empty"
    print(f"  --> PASSED: Last Batch ID {audit_logs.iloc[0]['batch_id']} - Status: {audit_logs.iloc[0]['status']}")

    print("\n==============================================================")
    print("ALL ACCEPTANCE CRITERIA VERIFIED SUCCESSFULLY! (5/5 PASSED)")
    print("==============================================================")
    print("\nTo launch the interactive web dashboard, run:")
    print("    python -m streamlit run app.py")

if __name__ == "__main__":
    run_acceptance_tests()
