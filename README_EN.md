# Medical AI Clinical Semantic Alignment Validator

## Product Positioning

Targeted at **Information Center / Medical Affairs Department**, this tool allows users to upload AI product output conclusions alongside the hospital's laboratory test item dictionary. It automatically identifies semantic inconsistencies between AI-referenced test items / imaging feature definitions and the hospital's HIS/LIS/EMR/Insurance system dictionaries, outputting a difference report with clinical impact grading and remediation recommendations.

## Core Modules

| Module | Responsibility |
|--------|----------------|
| **semanticExtractor** | Semantic Premise Extractor: Parses AI product output (JSON/TXT/PDF), extracts test item references, performs NER disambiguation and standardization |
| **dictComparator** | Multi-System Dictionary Comparison Engine: Reads hospital dictionary CSV, exact matching + fuzzy matching + difference matrix |
| **impactGrader** | Clinical Impact Grader: Frequency calculation + impact scope grading + comprehensive risk rating |
| **reportGenerator** | Difference Report Generator: JSON / Markdown / PDF output in three formats |

## Tech Stack

- **Backend**: Python 3.11 + FastAPI + Typer CLI + SQLite
- **Frontend**: React 18 + Vite + TypeScript
- **PDF Generation**: ReportLab / WeasyPrint
- **Containerization**: Docker + docker-compose

## Installation Dependencies

```bash
pip install -r requirements.txt
```

## Quick Start

### CLI Validation

```bash
python -m src.cli.cli validate --ai-report ./data/sample_ai_report.json --dict ./data/sample_dict.csv --output ./output
```

### API Service

```bash
docker-compose up api
```

Access http://localhost:8000/docs to view the OpenAPI documentation.

### API Authentication

API routes (`/api/v1/*`) require `X-API-Key` header by default.

**Environment Variable Configuration:**

```bash
# Comma-separated list of allowed keys
API_KEYS=key1,key2,key3

# Set to false to temporarily disable authentication (for development/testing only)
AUTH_ENABLED=false
```

**Extending to JWT / Real API Key:**

The current `APIKeyAuthMiddleware` in `src/api/middleware.py` is a stub implementation. For production, it can be replaced with:

- **JWT Verification**: Use `python-jose` to verify RS256/HS256 tokens, parse `sub`/`exp` and other claims
- **OAuth2**: Integrate with hospital SSO or Keycloak, verify Bearer tokens
- **Database Key Validation**: Replace `API_KEYS` with database/Redis key lookups, or use `bcrypt` to verify key hashes

Replacement approach: modify the authentication logic in the `dispatch` method of `src/api/middleware.py` without touching `main.py`.

### Frontend

```bash
cd frontend && npm install && npm run dev
```

## Directory Structure

```
semantic-align-validator/
├── src/
│   ├── extractor/      # Semantic premise extractor
│   ├── comparator/     # Dictionary comparison engine
│   ├── grader/        # Clinical impact grader
│   ├── reporter/      # Report generator
│   ├── api/           # FastAPI interface
│   ├── cli/           # Typer CLI
│   ├── config/        # Configuration loader
│   └── shared/        # Shared types and utilities
├── tests/             # Test suite
├── data/              # Synthetic sample data
├── frontend/          # React frontend
├── logs/              # Audit logs
└── output/            # Report output
```

## Complete Installation and Usage Workflow

### Prerequisites

- Python 3.11+
- Node.js 18+ (frontend)
- Docker & docker-compose (containerized deployment)

### Step 1: Install Dependencies

```bash
# Backend dependencies
pip install -r requirements.txt

# Frontend dependencies
cd frontend && npm install && cd ..
```

### Step 2: Prepare Data

Save AI product output in any of the following formats in the `data/` directory:

**JSON format (recommended):**
```json
{
  "conclusions": [
    {
      "item": "GLU",
      "finding": "Fasting blood glucose elevated, recommend recheck",
      "confidence": 0.92
    }
  ],
  "test_items_referenced": ["GLU", "HbA1c", "Cr"]
}
```

**TXT format:**
```
Test item: GLU (Fasting Blood Glucose): Elevated
Test item: HbA1c: Normal
```

Hospital dictionary should be prepared in CSV format (recommended export from Information Center), format example:

```csv
name,his_code,lis_code,emr_code,insurance_code,reference_range,unit
Fasting Blood Glucose,GLU-F,GLU001,EMR-GLU01,310201,3.9-6.1,mmol/L
Hemoglobin A1c,HbA1c,HBA001,EMR-HBA01,310301,4.0-6.0,%
```

### Step 3: Run Locally

**CLI Validation (no API service):**
```bash
python -m src.cli.cli validate \
  --ai-report ./data/sample_ai_report.json \
  --dict ./data/sample_dict.csv \
  --output ./output
```

**API Service (local development):**
```bash
# Start backend API (default port 8000)
python -m uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

# New terminal: Start frontend
cd frontend && npm run dev
```

**Docker Deployment (recommended for production):**
```bash
# Build and start all services (API + frontend)
docker-compose up -d

# Start API service only
docker-compose up -d api

# Start frontend only
docker-compose up -d frontend
```

### Step 4: API Call Examples

**Validation endpoint:**
```bash
curl -X POST http://localhost:8000/api/v1/validate \
  -H "X-API-Key: your-api-key" \
  -F "ai_report=@./data/sample_ai_report.json" \
  -F "dict_file=@./data/sample_dict.csv"
```

**Get report:**
```bash
curl http://localhost:8000/api/v1/report/<run_id> \
  -H "X-API-Key: your-api-key"
```

**Validation history list:**
```bash
curl http://localhost:8000/api/v1/runs \
  -H "X-API-Key: your-api-key"
```

**Health checks:**
```bash
curl http://localhost:8000/api/v1/health
curl http://localhost:8000/api/v1/ready
```

### Step 5: Frontend Access

- Local development frontend: http://localhost:5173
- Docker deployed frontend:
  - Standalone frontend service: http://localhost:5173 (`docker-compose up -d frontend`)
  - FastAPI hosted (same port as API): http://localhost:8000 (serves frontend build artifacts directly)
- Docker Compose unified deployment: `docker-compose up -d` starts both API + frontend
- Access `/docs` to view OpenAPI interface documentation

### Step 6: Acceptance Confirmation

1. CLI or API returns exit code 0 and `output/` directory generates report file
2. Report contains difference item list, each with `item_name`, `affected_systems`, `clinical_impact`, `remediation`
3. Frontend page displays validation record list; clicking allows drilling down to view difference details

## Known Limitations and Degradation Handling

| Scenario | Limitation | Degradation Handling |
|----------|------------|----------------------|
| PDF parsing failure | Scanned or image-based PDFs cannot extract text | Prompt user to manually copy text as TXT, or export as JSON format |
| LLM disambiguation unavailable | No locally compatible API | Automatically degrade to exact matching (ner_confidence=1.0), return highest confidence result when multiple candidates |
| Dictionary encoding missing | Some items have no encoding in certain systems | Attribute to that system's dictionary version, mark as "Master Data Governance" remediation suggestion |
| Dictionary format error | CSV required fields missing or encoding duplicates | Friendly error message with line number, does not interrupt other item comparisons |
| API Key not configured | No valid Key configured in production | Warning on startup; please configure `API_KEYS` environment variable for production deployment |
| Large file upload | AI report or dictionary file too large | API processes asynchronously; large files return `202 Accepted`, poll `/report/{run_id}` for results |

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
