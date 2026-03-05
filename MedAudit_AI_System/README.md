# MedAudit AI — Medical Bill Fraud Detection System

> AI-powered multi-agent system for detecting overcharges and fraud in Indian medical bills.  
> Built with FastAPI · React · XGBoost · FAISS · PostgreSQL · D3.js

---

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        FRONTEND (React + Vite)                  │
│  Dashboard · Upload · BillHistory · FraudAnalysis               │
│  AgentReasoning · FraudNetwork (D3) · AdminDashboard            │
└────────────────────────┬────────────────────────────────────────┘
                         │ REST API (JWT auth)
┌────────────────────────▼────────────────────────────────────────┐
│                     BACKEND (FastAPI)                           │
│                                                                 │
│  ┌──────────────────── Agent Pipeline ──────────────────────┐  │
│  │  PerceptionAgent  →  OCR + structured bill extraction    │  │
│  │        ↓                                                  │  │
│  │  RiskIntelligenceAgent  →  XGBoost + Z-score anomalies   │  │
│  │        ↓                                                  │  │
│  │  InsuranceReasoningAgent  →  FAISS RAG + policy checks   │  │
│  │        ↓                                                  │  │
│  │  DecisionNegotiationAgent  →  Debate + dispute letter     │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                 │
│  PostgreSQL (bills, users, results)  ·  SQLite (agent memory)  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### Option 1 — Docker (Recommended)

```bash
# 1. Clone and start all services
git clone <repo-url>
cd MedAudit_AI_System
docker-compose up --build

# 2. Services available at:
#    Frontend:  http://localhost:3000
#    Backend:   http://localhost:8000
#    API Docs:  http://localhost:8000/api/docs

# 3. Train the XGBoost model (first run only)
docker exec -it <backend_container_name> python -m app.services.training_data

# 4. Create admin user
docker exec -it <backend_container_name> python scripts/seed_admin.py
```

### Option 2 — Local Development

#### Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install system dependencies (Ubuntu/Debian)
sudo apt-get install tesseract-ocr tesseract-ocr-eng poppler-utils

# Set environment variables
export DATABASE_URL="postgresql+asyncpg://mba_user:mba_pass@localhost:5432/medical_bill_analyzer"
export SECRET_KEY="your-secret-key-min-32-chars"

# Start PostgreSQL (if not using Docker)
docker run -d -p 5432:5432 \
  -e POSTGRES_USER=mba_user \
  -e POSTGRES_PASSWORD=mba_pass \
  -e POSTGRES_DB=medical_bill_analyzer \
  postgres:16-alpine

# Run backend
uvicorn app.main:app --reload --port 8000

# Train ML model (separate terminal)
python -m app.services.training_data
```

#### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev

# App available at: http://localhost:5173
```

---

## 📁 Project Structure

```
MedAudit_AI_System/
├── backend/
│   ├── app/
│   │   ├── main.py                        # FastAPI entry point
│   │   ├── agents/
│   │   │   ├── base.py                    # BaseAgent, AgentContext, AgentMessage
│   │   │   ├── perception_agent.py        # OCR + bill parsing
│   │   │   ├── risk_intelligence_agent.py # XGBoost + Z-score
│   │   │   ├── insurance_reasoning_agent.py # FAISS RAG + policy
│   │   │   └── decision_negotiation_agent.py # Debate + letter
│   │   ├── coordinator/
│   │   │   └── agent_coordinator.py       # Pipeline orchestrator
│   │   ├── api/routes/
│   │   │   ├── auth.py                    # JWT auth endpoints
│   │   │   ├── bills.py                   # Bill upload/list
│   │   │   ├── analysis.py                # Pipeline trigger + results
│   │   │   ├── users.py                   # Profile management
│   │   │   └── admin.py                   # Admin stats + fraud network
│   │   ├── models/                        # SQLAlchemy ORM models
│   │   ├── config/settings.py             # Pydantic settings
│   │   ├── database/session.py            # DB engine + sessions
│   │   └── services/
│   │       ├── auth_service.py            # JWT + bcrypt
│   │       └── training_data.py           # XGBoost trainer
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── App.tsx                        # Router + auth guard
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx
│   │   │   ├── UploadBill.tsx
│   │   │   ├── BillHistory.tsx
│   │   │   ├── FraudAnalysis.tsx          # Main analysis view
│   │   │   ├── AgentReasoning.tsx         # Pipeline trace
│   │   │   ├── FraudNetwork.tsx           # D3 graph (admin)
│   │   │   ├── AdminDashboard.tsx
│   │   │   └── AuthPages.tsx
│   │   ├── components/
│   │   │   ├── ui/                        # Card, Badge, Button, RiskGauge…
│   │   │   └── layout/AppLayout.tsx       # Sidebar navigation
│   │   ├── services/api.ts                # Axios API client
│   │   ├── hooks/useAuth.tsx              # Auth context
│   │   ├── lib/utils.ts                   # INR formatter, cn()
│   │   └── types/index.ts                 # TypeScript interfaces
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   └── Dockerfile
├── docker/
│   └── nginx.conf                         # Nginx reverse proxy
├── datasets/
│   ├── sample_bills.csv                   # Sample training data
│   ├── sample_bill_text.txt               # OCR test bill
│   └── cghs_benchmarks.json               # National price reference
├── scripts/
│   ├── seed_admin.py                      # Create admin user
│   └── test_pipeline.py                   # Quick pipeline smoke test
├── docker-compose.yml
└── README.md
```

---

## 🤖 Agent Pipeline Details

### Risk Score Formula
```
final_risk = 0.50 × XGBoost_score
           + 0.30 × statistical_anomaly_score   (Z-score based)
           + 0.20 × hospital_baseline_deviation
```

### XGBoost Features (12-dimensional)
| # | Feature | Description |
|---|---------|-------------|
| 0 | log(total_bill) | Log-scaled total bill amount |
| 1 | item_count | Number of line items |
| 2 | duplicate_count | Duplicate charge entries |
| 3 | anomaly_count | Items with Z-score > 2 |
| 4 | avg_overcharge_pct | Mean overcharge across anomalies |
| 5 | max_z_score | Worst statistical outlier |
| 6 | gst_fraction | GST as fraction of total |
| 7 | ayushman_eligible | PMJAY card present |
| 8 | tier_encoded | City tier (metro=3, tier3=0) |
| 9 | has_icu | ICU charges present |
| 10 | has_surgery | Surgical procedure detected |
| 11 | night_admission | Night/emergency admission |

### Insurance RAG
The FAISS index contains 8 policy chunk embeddings (room rent, pre-auth, GST exclusions, sub-limits, duplicates, co-pay, PMJAY caps, waiting periods). Queries are embedded using character-level hashing (production: swap for `SentenceTransformer("all-MiniLM-L6-v2")`).

Supported insurers: Star Health · HDFC ERGO · Niva Bupa · ICICI Lombard · New India · Ayushman Bharat (PMJAY) · CGHS

---

## 🔑 API Reference

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/auth/register` | Register new user |
| POST | `/api/auth/login` | Get JWT token |
| GET | `/api/auth/me` | Current user info |
| POST | `/api/bills/upload` | Upload bill (PDF/image) |
| GET | `/api/bills/` | List user's bills |
| POST | `/api/analysis/analyze/{id}` | Trigger full pipeline |
| GET | `/api/analysis/result/{id}` | Fetch analysis result |
| GET | `/api/analysis/dispute-letter/{id}` | Download dispute letter |
| POST | `/api/analysis/feedback/{id}` | Submit outcome feedback |
| GET | `/api/admin/stats` | Platform statistics (admin) |
| GET | `/api/admin/fraud-network` | Hospital fraud graph (admin) |
| GET | `/api/admin/hospital-pricing` | CGHS benchmark table (admin) |

Interactive Swagger UI: `http://localhost:8000/api/docs`

---

## ⚙️ Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | postgres://... | PostgreSQL connection string |
| `SECRET_KEY` | *(required)* | JWT signing secret (min 32 chars) |
| `XGBOOST_MODEL_PATH` | `models/fraud_xgb.json` | Trained model path |
| `FAISS_INDEX_PATH` | `data/policy_index.faiss` | Policy vector index |
| `DEBUG` | `false` | Enable SQLAlchemy query logging |

---

## 🧪 Testing the Pipeline

```bash
# Quick smoke test (no database required)
cd MedAudit_AI_System
python scripts/test_pipeline.py

# Expected output:
# Hospital      : Apollo Hospital
# Risk Score    : 0.7234 (HIGH)
# Anomalies     : 3
# Overcharge    : ₹28,500.00
# Strategy      : ESCALATE
```

---

## 🇮🇳 Indian Healthcare Features
- ₹ INR currency throughout all calculations
- GST breakdown (CGST / SGST / IGST) — excluded from insurance claims
- Ayushman Bharat PMJAY scheme eligibility detection
- ABHA ID capture and display
- 5 major Indian commercial insurers pre-configured
- CGHS rate benchmarks for 15+ procedures
- City-tier price multipliers (metro costs more than tier-3)
- State Medical Council and Consumer Court escalation paths in dispute letters

---

## 📄 License

MIT — free for personal, academic, and commercial use.
