# EY Risk Sales Intelligence Agent
**Sales Risk & Revenue Assurance Dashboard Automation**

A full-stack, multi-agent AI workflow for automating sales-data risk reviews with strict **human-in-the-loop (HITL)** guardrails. It runs strictly on **user-uploaded CSV/XLSX files** (no bundled sample or dummy datasets), handling varying column names, currencies, date formats, and row counts, plus an optional policy/footnote PDF and an engagement brief. All entity labels in templates/docs are anonymized (`Company A`, `Company B`, `Company X`, `Target Entity`, `Client Unit`).

## System Architecture

```text
+-------------------------------------------------------------------+
| Frontend (React + Vite + Tailwind CSS + TypeScript + Recharts)     |
| 3 Inputs: Entity Label | Sales CSV/XLSX (+PDF) | Engagement Brief |
| 6 Pages: Dashboard | 1-Profiling | 2-Scope | 3-Analytics |        |
|          4-Reporting & Exports | 5-Audit & Validation             |
+---------------------------------+---------------------------------+
                                  | REST / Multipart HTTP
                                  v
+-------------------------------------------------------------------+
| Backend API & HITL Gatekeeper (Python FastAPI)                   |
| - Enforces HITL Gate 1: Scope Approval -> Analytics               |
| - Enforces HITL Gate 2: Judgement Review -> Exports Unlocked      |
+---------------------------------+---------------------------------+
                                  |
         +------------------------+------------------------+
         v                                                 v
+---------------------------------+     +----------------------------+
| LangGraph Prep Graph            |     | LangGraph Analytics Graph  |
| profiler -> policy_agent        |     | analytics_agent (metrics)  |
| -> scope_parser_agent           |     | -> judgement_agent (rules) |
| -> ground_truth_builder         |     | -> validator_agent         |
+---------------------------------+     |    (max 2 retries)         |
                                        +----------------------------+
```

## Any-CSV Compatibility
- **No bundled sample/fake data:** `sample_data/` has been removed; every session requires a real user-uploaded CSV or XLSX file.
- **Schema-agnostic profiling:** `backend/profiler.py` normalizes headers and maps aliases with token-boundary matching, plus currency auto-detection (`USD`, `INR`, `EUR`, `GBP`).
- **Manual override & exclusions:** On **1 — Data Profiling**, you can override column mappings or exclude specific row indices before approving scope.

## Quick Start

### 1. Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env       # Optional: add GEMINI_API_KEY
uvicorn main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` and upload your CSV/XLSX export.
