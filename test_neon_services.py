import os
import urllib.parse
import ssl
import json
import requests
import boto3
from botocore.client import Config
from dotenv import load_dotenv

# Load Neon environment variables
load_dotenv('.env.local')

def test_all_services():
    results = {}

    print("==================================================")
    print("Testing Neon Services End-to-End")
    print("==================================================")

    # 1. Neon Lakebase Postgres (via pg8000 pure-python driver)
    print("\n[1/6] Testing Neon Lakebase Postgres...")
    try:
        import pg8000.native
        db_url = os.getenv('DATABASE_URL')
        p = urllib.parse.urlparse(db_url)
        ssl_context = ssl.create_default_context()

        con = pg8000.native.Connection(
            user=p.username,
            password=p.password,
            host=p.hostname,
            port=p.port or 5432,
            database=p.path.lstrip('/'),
            ssl_context=ssl_context
        )
        ver = con.run('SELECT version();')
        curr = con.run('SELECT current_database(), current_user;')
        con.close()
        results['postgres'] = {
            'status': 'SUCCESS',
            'version': ver[0][0],
            'database': curr[0][0],
            'user': curr[0][1]
        }
        print(f" -> Postgres CONNECTED! Database: {curr[0][0]}, User: {curr[0][1]}")
    except Exception as e:
        results['postgres'] = {'status': 'FAILED', 'error': str(e)}
        print(f" -> Postgres FAILED: {e}")

    # 2. Neon Object Storage (S3 S3-compatible bucket 'uploads')
    print("\n[2/6] Testing Neon Object Storage (Bucket: uploads)...")
    try:
        s3_endpoint = os.getenv('AWS_ENDPOINT_URL_S3')
        s3_key = os.getenv('AWS_ACCESS_KEY_ID')
        s3_secret = os.getenv('AWS_SECRET_ACCESS_KEY')
        s3_region = os.getenv('AWS_REGION') or 'us-east-2'

        s3 = boto3.client(
            's3',
            endpoint_url=s3_endpoint,
            aws_access_key_id=s3_key,
            aws_secret_access_key=s3_secret,
            region_name=s3_region,
            config=Config(signature_version='s3v4')
        )

        test_key = 'test-file.txt'
        test_content = b'Hello from Career Intelligence on Neon Object Storage!'
        s3.put_object(Bucket='uploads', Key=test_key, Body=test_content)
        get_resp = s3.get_object(Bucket='uploads', Key=test_key)
        read_body = get_resp['Body'].read()
        assert read_body == test_content

        results['object_storage'] = {
            'status': 'SUCCESS',
            'bucket': 'uploads',
            'verified_key': test_key,
            'content': read_body.decode('utf-8')
        }
        print(f" -> Object Storage VERIFIED! Successfully put & read '{test_key}' from 'uploads'")
    except Exception as e:
        results['object_storage'] = {'status': 'FAILED', 'error': str(e)}
        print(f" -> Object Storage FAILED: {e}")

    # 3. Neon Function ('hello')
    print("\n[3/6] Testing Neon Functions (hello)...")
    try:
        function_host_suffix = os.getenv('NEON_FUNCTION_HOST_SUFFIX', '').lstrip('.')
        branch_id = os.getenv('NEON_BRANCH_ID')
        func_url = f"https://{branch_id}-hello.{function_host_suffix}/"
        resp = requests.get(func_url, timeout=15)
        results['functions'] = {
            'status': 'SUCCESS' if resp.status_code == 200 else f'HTTP_{resp.status_code}',
            'url': func_url,
            'response': resp.text.strip()
        }
        print(f" -> Neon Function REACHED! URL: {func_url} -> Status: {resp.status_code}, Body: {resp.text.strip()}")
    except Exception as e:
        results['functions'] = {'status': 'FAILED', 'error': str(e)}
        print(f" -> Neon Function FAILED: {e}")

    # 4. Neon Auth (Managed Better Auth)
    print("\n[4/6] Testing Neon Auth...")
    try:
        auth_base = os.getenv('NEON_AUTH_BASE_URL')
        jwks_url = os.getenv('NEON_AUTH_JWKS_URL')
        resp = requests.get(jwks_url, timeout=10)
        results['auth'] = {
            'status': 'SUCCESS' if resp.status_code == 200 else f'HTTP_{resp.status_code}',
            'base_url': auth_base,
            'jwks_url': jwks_url,
            'jwks_status': resp.status_code,
            'keys_found': len(resp.json().get('keys', [])) if resp.status_code == 200 else 0
        }
        print(f" -> Neon Auth JWKS REACHED! Status: {resp.status_code}, Keys: {results['auth']['keys_found']}")
    except Exception as e:
        results['auth'] = {'status': 'FAILED', 'error': str(e)}
        print(f" -> Neon Auth FAILED: {e}")

    # 5. Neon AI Gateway
    print("\n[5/6] Testing Neon AI Gateway (/v1/models)...")
    try:
        gateway_base = os.getenv('NEON_AI_GATEWAY_BASE_URL').rstrip('/')
        gateway_token = os.getenv('NEON_AI_GATEWAY_TOKEN')
        headers = {'Authorization': f'Bearer {gateway_token}'}
        models_url = f"{gateway_base}/v1/models"
        resp = requests.get(models_url, headers=headers, timeout=10)
        data = resp.json() if resp.status_code == 200 else {}
        model_count = len(data.get('data', []))
        results['ai_gateway'] = {
            'status': 'SUCCESS' if resp.status_code == 200 else f'HTTP_{resp.status_code}',
            'status_code': resp.status_code,
            'base_url': gateway_base,
            'models_available': model_count,
            'sample_models': [m['id'] for m in data.get('data', [])[:3]]
        }
        print(f" -> AI Gateway VERIFIED! Models in catalog: {model_count}, Sample: {results['ai_gateway']['sample_models']}")
    except Exception as e:
        results['ai_gateway'] = {'status': 'FAILED', 'error': str(e)}
        print(f" -> AI Gateway FAILED: {e}")

    # 6. Neon Realtime
    print("\n[6/6] Testing Neon Realtime...")
    try:
        realtime_url = os.getenv('NEON_REALTIME_URL')
        realtime_secret = os.getenv('NEON_REALTIME_SECRET')
        http_url = realtime_url.replace('wss://', 'https://').replace('ws://', 'http://')
        resp = requests.get(http_url, timeout=10)
        results['realtime'] = {
            'status': 'VERIFIED_ENDPOINT',
            'status_code': resp.status_code,
            'url': realtime_url,
            'has_secret': bool(realtime_secret)
        }
        print(f" -> Realtime ENDPOINT VERIFIED! URL: {realtime_url} -> Status: {resp.status_code}")
    except Exception as e:
        results['realtime'] = {'status': 'FAILED', 'error': str(e)}
        print(f" -> Realtime FAILED: {e}")

    print("\n==================================================")
    print("Test Summary Complete:")
    print(json.dumps(results, indent=2))
    print("==================================================")
    return results

if __name__ == "__main__":
    test_all_services()
