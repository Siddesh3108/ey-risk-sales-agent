from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

from profiler import load_dataframe
from agents import build_prep_graph, build_analytics_graph
from exporters import build_excel_audit_pack, build_exceptions_csv, build_stakeholder_email

load_dotenv()

CONFIG: Dict[str, Any] = json.loads((Path(__file__).parent / "report_template_config.json").read_text(encoding="utf-8"))
app = FastAPI(title="EY Risk Sales Intelligence Agent", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

SESSIONS: Dict[str, Dict[str, Any]] = {}
PREP_GRAPH = build_prep_graph()
ANALYTICS_GRAPH = build_analytics_graph()


class MappingOverrideRequest(BaseModel):
    overrides: Dict[str, Optional[str]]
    excluded_indices: Optional[List[int]] = None
    data_verified: bool = False


class ScopeApprovalRequest(BaseModel):
    selected_scope: str


def _get_session(session_id: str) -> Dict[str, Any]:
    if session_id not in SESSIONS:
        raise HTTPException(status_code=404, detail="Session not found.")
    return SESSIONS[session_id]


@app.get("/api/health")
def health():
    return {"status": "ok", "template_version": CONFIG["template_version"]}


@app.post("/api/session/start")
async def start_session(
    entity_label: str = Form("Company A"),
    brief: str = Form(...),
    sales_file: UploadFile = File(...),
    policy_file: Optional[UploadFile] = File(None),
):
    if not brief or not brief.strip():
        raise HTTPException(status_code=400, detail="Engagement brief is required.")
    sales_bytes = await sales_file.read()
    if not sales_bytes:
        raise HTTPException(status_code=400, detail="Uploaded sales file is empty.")
    try:
        df = load_dataframe(sales_bytes, sales_file.filename or "sales.csv")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    policy_bytes = await policy_file.read() if policy_file else None
    policy_filename = policy_file.filename if policy_file else None
    state = PREP_GRAPH.invoke({
        "df": df,
        "filename": sales_file.filename or "sales.csv",
        "policy_bytes": policy_bytes,
        "policy_filename": policy_filename,
        "brief": brief,
        "entity_label": entity_label.strip() or "Company A",
        "config": CONFIG,
        "audit_log": [],
    })
    session_id = str(uuid.uuid4())
    SESSIONS[session_id] = {
        "session_id": session_id,
        "entity_label": entity_label.strip() or "Company A",
        "df": df,
        "filename": sales_file.filename or "sales.csv",
        "brief": brief,
        "profile": state["profile"],
        "policy_rules": state["policy_rules"],
        "scope": state["scope"],
        "ground_truth": state["ground_truth"],
        "metrics": None,
        "judgement": None,
        "validation": None,
        "audit_log": state["audit_log"],
        "approvals": {"data_verified": False, "scope_approved": False, "selected_scope": None, "judgement_reviewed": False},
        "excluded_indices": [],
    }
    return {k: v for k, v in SESSIONS[session_id].items() if k != "df"}


@app.post("/api/session/{session_id}/profiling/override")
def override_mapping(session_id: str, req: MappingOverrideRequest):
    s = _get_session(session_id)
    state = PREP_GRAPH.invoke({
        "df": s["df"], "filename": s["filename"], "policy_bytes": None, "policy_filename": None,
        "brief": s["brief"], "entity_label": s["entity_label"], "config": CONFIG,
        "overrides": req.overrides, "audit_log": s["audit_log"],
    })
    s["profile"], s["ground_truth"] = state["profile"], state["ground_truth"]
    s["excluded_indices"] = req.excluded_indices or []
    s["approvals"]["data_verified"] = req.data_verified
    s["audit_log"] = state["audit_log"] + [{"agent": "human_in_the_loop", "detail": f"Mapping updated; verified={req.data_verified}"}]
    return {k: v for k, v in s.items() if k != "df"}


@app.post("/api/session/{session_id}/scope/approve")
def approve_scope(session_id: str, req: ScopeApprovalRequest):
    s = _get_session(session_id)
    s["approvals"]["scope_approved"] = True
    s["approvals"]["selected_scope"] = req.selected_scope
    log = s["audit_log"] + [{"agent": "human_in_the_loop", "detail": f"Scope approved: {req.selected_scope}"}]
    state = ANALYTICS_GRAPH.invoke({
        "df": s["df"], "filename": s["filename"], "profile": s["profile"], "config": CONFIG,
        "policy_rules": s["policy_rules"], "ground_truth": s["ground_truth"],
        "excluded_indices": s["excluded_indices"], "retry_count": 0, "audit_log": log,
    })
    s["metrics"], s["judgement"], s["validation"], s["audit_log"] = state["metrics"], state["judgement"], state["validation"], state["audit_log"]
    return {k: v for k, v in s.items() if k != "df"}


@app.post("/api/session/{session_id}/judgement/review")
def review_judgement(session_id: str):
    s = _get_session(session_id)
    if not s["metrics"]: raise HTTPException(status_code=400, detail="Run scope approval & analytics first.")
    s["approvals"]["judgement_reviewed"] = True
    s["audit_log"].append({"agent": "human_in_the_loop", "detail": "Risk Judgement Table reviewed and signed off."})
    return {k: v for k, v in s.items() if k != "df"}


@app.get("/api/session/{session_id}/report/email")
def get_email(session_id: str):
    s = _get_session(session_id)
    if not s["approvals"]["judgement_reviewed"]: raise HTTPException(status_code=403, detail="Blocked until Judgement Table is reviewed.")
    return build_stakeholder_email(s, CONFIG)


@app.get("/api/session/{session_id}/export/xlsx")
def export_xlsx(session_id: str):
    s = _get_session(session_id)
    if not s["approvals"]["judgement_reviewed"]: raise HTTPException(status_code=403, detail="Blocked until Judgement Table is reviewed.")
    return Response(content=build_excel_audit_pack(s), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": 'attachment; filename="sales_risk_audit_pack.xlsx"'})


@app.get("/api/session/{session_id}/export/csv")
def export_csv(session_id: str):
    s = _get_session(session_id)
    if not s["approvals"]["judgement_reviewed"]: raise HTTPException(status_code=403, detail="Blocked until Judgement Table is reviewed.")
    return Response(content=build_exceptions_csv(s), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="sales_risk_exceptions.csv"'})


# Serve built React frontend (frontend/dist) if present — enables single-port Replit hosting
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

FRONTEND_DIST = Path(__file__).parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found.")
        candidate = FRONTEND_DIST / full_path
        if candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
