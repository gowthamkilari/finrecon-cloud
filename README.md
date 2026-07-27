# FinRecon Cloud
Cloud-ready Financial Reconciliation & Exception Management Platform.

## Features
- Upload internal ledger + external settlement CSVs
- Exact ID matching and exception classification
- Amount, settlement-date, reference, missing-record and duplicate breaks
- Reconciliation KPIs and exception table
- FastAPI REST endpoint
- Docker + Render deployment configuration
- Synthetic 100K transaction generator

## Run locally
```bash
python -m venv .venv
# activate the environment, then:
pip install -r requirements.txt
python generate_data.py
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000

## Expected CSV columns
transaction_id, trade_date, settlement_date, account, currency, amount, reference_id

## Cloud deployment
Push this folder to GitHub, create a new Render Web Service from the repository, and Render can build from the included Dockerfile/render.yaml.

## Next production upgrades
PostgreSQL persistence, user auth, exception ownership/status/ageing, downloadable reports, S3 ingestion, scheduled reconciliation, CloudWatch monitoring, and Power BI reporting.

## V2 additions
- Persistent reconciliation runs and exceptions with SQLAlchemy
- SQLite locally; PostgreSQL through `DATABASE_URL` in cloud
- Exception work queue with OPEN / INVESTIGATING / RESOLVED workflow
- Exception ownership updates through REST API
- Run history and exception APIs
- Render PostgreSQL blueprint and `.env.example`

### V2 API endpoints
- `POST /api/reconcile`
- `GET /api/runs`
- `GET /api/exceptions?run_id=<id>&status=OPEN`
- `PATCH /api/exceptions/{id}`
- `GET /health`

### Local run
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Then open `http://127.0.0.1:8000`.

## V3 additions
- AWS S3-ready source-file storage with automatic local fallback
- PostgreSQL-ready persistence
- Exception audit trail
- Portfolio dashboard metrics API (`GET /api/dashboard`)
- Downloadable exception report (`GET /api/runs/{run_id}/report.csv`)
- Audit endpoint (`GET /api/exceptions/{id}/audit`)
- Cloud configuration through environment variables; never commit AWS secrets

### AWS setup
Create a private S3 bucket, set `S3_BUCKET` and `AWS_REGION`, and provide credentials through your cloud platform/IAM role. For a portfolio deployment, prefer an IAM role or narrowly scoped IAM user that can only PutObject/GetObject in the project bucket.
