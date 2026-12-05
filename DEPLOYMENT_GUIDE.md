# Step-by-Step Cloud Deployment & Credentials Guide

This guide covers all required credentials and exact steps to deploy **Meylo Career Intelligence** across **Neon Cloud**, **Render (Full-Stack FastAPI)**, **GitHub Pages**, and **Docker**.

---

## Part 1: Credentials Checklist

> **Security Note:** Never commit `.env` or `.env.local` to GitHub (both are already ignored in `.gitignore`). Your working project root already has all 15 variables populated in `.env.local` and `.env`. Use `.env.example` as a reference template.

### Required for Database & Core App
| Environment Variable | Purpose | Where to Get It |
| --- | --- | --- |
| `DATABASE_URL` | Pooled Neon Postgres connection string for API queries | Copy from `.env.local` or **Neon Console** -> *Connect* -> *Connection pooling ON* |
| `DATABASE_URL_UNPOOLED` | Direct Neon Postgres connection string for schema/DDL | Copy from `.env.local` or **Neon Console** -> *Connect* -> *Connection pooling OFF* |

### Optional / Neon Platform Services (`/api/neon/*` routes)
| Environment Variable | Purpose | Value / Source |
| --- | --- | --- |
| `NEON_BRANCH` | Active Neon branch name | `production` |
| `NEON_BRANCH_ID` | Active Neon branch ID | `br-restless-heart-beqasqu5` |
| `NEON_FUNCTION_HOST_SUFFIX` | Neon Functions compute domain suffix | `.compute.c-9.us-east-2.aws.neon.tech` |
| `AWS_REGION` | Storage region | `us-east-2` |
| `NEON_AUTH_BASE_URL` | Managed Better Auth issuer URL | Copy from `.env.local` or Neon Auth settings |
| `NEON_AUTH_JWKS_URL` | Public JWKS URL for JWT validation | Copy from `.env.local` or Neon Auth settings |
| `NEON_AI_GATEWAY_BASE_URL` | Neon AI Gateway OpenAI-compatible base URL | Copy from `.env.local` |
| `NEON_AI_GATEWAY_TOKEN` | Bearer token for AI Gateway | Copy from `.env.local` |
| `AWS_ENDPOINT_URL_S3` | Neon Object Storage S3 endpoint | Copy from `.env.local` |
| `AWS_ACCESS_KEY_ID` | S3 bucket credential ID (`uploads`) | Copy from `.env.local` |
| `AWS_SECRET_ACCESS_KEY` | S3 bucket secret key | Copy from `.env.local` |
| `NEON_REALTIME_URL` | Neon Realtime WebSocket URL | Copy from `.env.local` |
| `NEON_REALTIME_SECRET` | Neon Realtime token signing secret | Copy from `.env.local` |

To refresh all Neon-managed keys locally at any time:
```bash
neon env pull
```
*(On Windows PowerShell with execution policy restrictions, run `cmd /c neon env pull`.)*

---

## Part 2: Deploy Full-Stack FastAPI App on Render (Recommended)

Render hosts both the FastAPI Python backend (`server.py`) and the web dashboard (`web/index.html`) on a single HTTPS URL using `render.yaml`.

### Step 1: Ensure GitHub `main` Branch Is Up to Date
```bash
git status
git push origin main
```

### Step 2: Create the Render Blueprint
1. Log in to **Render Dashboard** (`https://dashboard.render.com/`).
2. Click **New +** -> **Blueprint**.
3. Connect your GitHub repository: `lokesh-gojo/Career-Intelligence` (branch `main`).
4. Render automatically detects `render.yaml` and creates:
   - **Service Name:** `meylo-career-intelligence-api`
   - **Runtime:** Python `3.11.9`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn server:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/api/health`

### Step 3: Paste Credentials into Render
During Blueprint creation (or later under **Service -> Environment**), paste the values from your local `.env.local` for every `sync: false` variable listed in Part 1:
- Minimum required: `DATABASE_URL`, `DATABASE_URL_UNPOOLED`
- For `/api/neon/*` endpoints: `NEON_BRANCH_ID`, `NEON_AUTH_BASE_URL`, `NEON_AUTH_JWKS_URL`, `NEON_AI_GATEWAY_BASE_URL`, `NEON_AI_GATEWAY_TOKEN`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_ENDPOINT_URL_S3`, `NEON_REALTIME_URL`, `NEON_REALTIME_SECRET`
- Already pre-filled in `render.yaml`: `PYTHON_VERSION`, `AWS_REGION`, `NEON_FUNCTION_HOST_SUFFIX`

### Step 4: Apply & Verify Render Live URL
1. Click **Apply** and wait for the build + deploy to turn **Live**.
2. Open your Render service URL (e.g. `https://meylo-career-intelligence-api.onrender.com`):
   - Check `https://<your-render-url>/api/health` -> expects `{"status":"ok","database_engine":"Neon Lakebase Postgres","neon_connected":true}`.
   - Open `https://<your-render-url>/` -> loads the complete dashboard directly.

---

## Part 3: GitHub Pages + Neon Functions Serverless API (Already Live)

GitHub Pages serves static files (`web/`) from the `gh-pages` branch, while `api/index.ts` runs on **Neon Functions** right alongside your Postgres database.

### Step 1: Redeploy Neon Function Backend (when `api/index.ts` changes)
```bash
cmd /c neon functions deploy api --project-id lucky-river-23261576 --branch br-restless-heart-beqasqu5 --src ./api/index.ts --runtime nodejs24
```
Live API URL:
- `https://br-restless-heart-beqasqu5-api.compute.c-9.us-east-2.aws.neon.tech`

*(Postgres `DATABASE_URL` is injected automatically inside Neon Functions—no manual password paste needed.)*

### Step 2: Publish Frontend Updates to GitHub Pages
```bash
git push origin main
git subtree push --prefix web origin gh-pages
```
In GitHub **Settings -> Pages**, keep **Source** set to `gh-pages` / `/ (root)`.
- Live URL: `https://lokesh-gojo.github.io/Career-Intelligence/`

### Step 3: Optional — Point GitHub Pages at Your Render Backend
By default, `web/static/js/app.js` connects GitHub Pages to the live Neon Function URL. To point it at your Render FastAPI server instead, open:
```text
https://lokesh-gojo.github.io/Career-Intelligence/?api=https://<your-render-url>
```

---

## Part 4: Deploy with Docker (Cloud Run / Railway / Fly.io)

Use the included `Dockerfile` (Python 3.11 slim, listens on `$PORT`, probes `/api/health`):

```bash
docker build -t meylo-career-intelligence .
docker run -p 8000:8000 --env-file .env.local meylo-career-intelligence
```
For managed container hosts (Cloud Run, Railway, Fly.io), deploy directly from the repo Dockerfile and configure the environment variables from `.env.example` in the provider dashboard.

---

## Part 5: Post-Deployment Verification Checklist

1. **Health Check:** `GET /api/health` returns `200 OK` with `"neon_connected": true`.
2. **KPIs:** `GET /api/kpis` returns live posting counts, company count, and disclosed salary median.
3. **Search & Apply Links:** `GET /api/jobs/search?page=1&page_size=5` returns postings with `application_url`.
4. **Hard Browser Refresh:** Press `Ctrl + Shift + R` after redeploying `gh-pages` so the browser fetches the latest `static/js/app.js`.
