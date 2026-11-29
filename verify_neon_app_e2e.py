import requests
import json
import time

BASE_URL = "http://127.0.0.1:8000"

def verify_all_endpoints():
    print("==================================================")
    print("Live Server Verification: Neon Integrated Endpoints")
    print(f"Target: {BASE_URL}")
    print("==================================================")

    endpoints = [
        ("/api/neon/status", "Unified Neon Services Health Probe"),
        ("/api/neon/postgres/counts", "Neon Lakebase Postgres Live Counts"),
        ("/api/neon/storage/files", "Neon Object Storage Files (Bucket: uploads)"),
        ("/api/neon/function/hello", "Neon Deployed Function (hello)"),
        ("/api/neon/ai/models", "Neon AI Gateway Model Catalog"),
        ("/api/neon/auth/jwks", "Neon Auth Managed Better Auth JWKS"),
        ("/api/kpis", "Macro Analytics KPIs"),
        ("/api/filters", "Job Filters & Regional Hubs"),
        ("/api/jobs/search?role=Data+Analyst&location=Bengaluru&page_size=3", "Job Search & Matching API"),
        ("/api/market-trends?role=Data+Analyst&location=Bengaluru", "Market Demand & Skill Analytics API")
    ]

    all_passed = True
    results = {}

    for path, description in endpoints:
        url = f"{BASE_URL}{path}"
        t0 = time.time()
        try:
            r = requests.get(url, timeout=30)
            elapsed_ms = round((time.time() - t0) * 1000, 2)
            passed = (r.status_code == 200)
            if not passed:
                all_passed = False
            
            print(f"[{'PASS' if passed else 'FAIL'}] {path:<28} | {r.status_code} OK | {elapsed_ms:>6.2f} ms | {description}")
            try:
                results[path] = {"status_code": r.status_code, "elapsed_ms": elapsed_ms, "data": r.json()}
            except:
                results[path] = {"status_code": r.status_code, "elapsed_ms": elapsed_ms, "text": r.text[:200]}
        except Exception as e:
            all_passed = False
            print(f"[FAIL] {path:<28} | ERROR: {e}")
            results[path] = {"error": str(e)}

    # Test POST /api/skill-gap
    try:
        t0 = time.time()
        r = requests.post(
            f"{BASE_URL}/api/skill-gap",
            json={"target_role": "Data Analyst", "user_skills": ["Python", "SQL"], "mode": "core"},
            timeout=30
        )
        elapsed_ms = round((time.time() - t0) * 1000, 2)
        passed = (r.status_code == 200)
        if not passed:
            all_passed = False
        print(f"[{'PASS' if passed else 'FAIL'}] {'/api/skill-gap':<28} | {r.status_code} OK | {elapsed_ms:>6.2f} ms | Career Recommendation & Roadmap API")
        results["/api/skill-gap"] = {"status_code": r.status_code, "elapsed_ms": elapsed_ms, "data": r.json()}
    except Exception as e:
        all_passed = False
        print(f"[FAIL] /api/skill-gap                | ERROR: {e}")
        results["/api/skill-gap"] = {"error": str(e)}

    print("\n==================================================")
    print("Detailed Endpoint Outputs:")
    print("==================================================")
    for path, res in results.items():
        print(f"\n--- {path} ---")
        print(json.dumps(res, indent=2))

    print("\n==================================================")
    print(f"Overall Result: {'ALL TESTS PASSED' if all_passed else 'SOME TESTS FAILED'}")
    print("==================================================")

    if not all_passed:
        exit(1)

if __name__ == "__main__":
    verify_all_endpoints()
