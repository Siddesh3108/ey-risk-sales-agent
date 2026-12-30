from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, TypedDict
import fitz
from langgraph.graph import StateGraph, END

from profiler import profile_dataframe
from ground_truth import build_ground_truth
from metrics import compute_sales_risk_metrics
from validator import validate_outputs


class AgentState(TypedDict, total=False):
    df: Any
    filename: str
    policy_bytes: Optional[bytes]
    policy_filename: Optional[str]
    brief: str
    entity_label: str
    config: Dict[str, Any]
    overrides: Optional[Dict[str, Optional[str]]]
    excluded_indices: Optional[List[int]]
    selected_scope: Optional[str]
    profile: Dict[str, Any]
    policy_rules: List[Dict[str, Any]]
    scope: Dict[str, Any]
    ground_truth: Dict[str, Any]
    metrics: Dict[str, Any]
    judgement: Dict[str, Any]
    validation: Dict[str, Any]
    retry_count: int
    audit_log: List[Dict[str, Any]]


def _log(state: AgentState, agent: str, detail: str) -> List[Dict[str, Any]]:
    log = list(state.get("audit_log", []))
    log.append({"agent": agent, "detail": detail})
    return log


def profiler_node(state: AgentState) -> AgentState:
    prof = profile_dataframe(state["df"], state["filename"], state.get("brief", ""), state.get("overrides"))
    return {"profile": prof, "audit_log": _log(state, "profiler", f"Profiled {prof['row_count']} rows from {state['filename']}")}


def policy_agent_node(state: AgentState) -> AgentState:
    rules: List[Dict[str, Any]] = []
    if state.get("policy_bytes") and state.get("policy_filename"):
        doc = fitz.open(stream=state["policy_bytes"], filetype="pdf")
        keywords = ["discount", "refund", "rebate", "cut-off", "cutoff", "approval", "credit", "return", "override"]
        for page_idx, page in enumerate(doc, start=1):
            for line in page.get_text("text").splitlines():
                if any(k in line.lower() for k in keywords) and len(line.strip()) > 15:
                    rules.append({"rule": line.strip()[:220], "source": f"[{state['policy_filename']}, Page {page_idx}]"})
                    if len(rules) >= 12: break
    return {"policy_rules": rules, "audit_log": _log(state, "policy_agent", f"Extracted {len(rules)} policy citations.")}


def scope_parser_node(state: AgentState) -> AgentState:
    brief = state.get("brief", "").strip()
    entity = state.get("entity_label", "Company A")
    mat_match = re.search(r"(\d+(?:\.\d+)?)\s*%", brief)
    materiality = float(mat_match.group(1)) / 100.0 if mat_match else state["config"]["thresholds"]["materiality_pct_of_sales"]
    focus_areas = []
    for kw, label in [
        ("discount", "Discount & Rebate Leakage"),
        ("refund", "Returns & Credit Note Abuse"),
        ("cut-off", "Cut-off & Channel Stuffing"),
        ("cutoff", "Cut-off & Channel Stuffing"),
        ("duplicate", "Duplicate Transaction Testing"),
        ("concentration", "Revenue Concentration Risk"),
    ]:
        if kw in brief.lower() and label not in focus_areas: focus_areas.append(label)
    if not focus_areas:
        focus_areas = ["Full Revenue Assurance", "Cut-off & Channel Stuffing", "Discount & Rebate Leakage"]
    scope = {
        "scope_objective": brief or f"Perform a sales risk and revenue assurance review for {entity}.",
        "focus_areas": focus_areas,
        "materiality_threshold": materiality,
        "open_questions": [
            "Are year-end manual journal adjustments included in this export?",
            "Should approved promotional rebates be excluded from discount leakage?",
        ],
        "options": [
            {"id": "full", "title": "Full Revenue Assurance", "pros": "Covers concentration, cut-off, leakage, duplicates, and outliers.", "cons": "Requires full review of all exception categories."},
            {"id": "leakage", "title": "Discount / Rebate Leakage Focus", "pros": "Fast targeted review of pricing, discounts, and credit notes.", "cons": "May miss end-of-period cut-off anomalies."},
            {"id": "cutoff", "title": "Cut-off & Channel Stuffing Focus", "pros": "Prioritizes late-period spikes, negative invoices, and overrides.", "cons": "Lighter focus on customer concentration."},
        ],
    }
    return {"scope": scope, "audit_log": _log(state, "scope_parser_agent", "Parsed engagement brief.")}


def ground_truth_node(state: AgentState) -> AgentState:
    gt = build_ground_truth(state["profile"], state["scope"], state.get("policy_rules", []), state["config"]["thresholds"]["confidence_review_cutoff"])
    return {"ground_truth": gt, "audit_log": _log(state, "ground_truth_builder", f"Built ground_truth ({len(gt['needs_human_review'])} needs review).")}


def analytics_node(state: AgentState) -> AgentState:
    m = compute_sales_risk_metrics(state["df"], state["filename"], state["profile"]["schema_mapping"], state["config"]["thresholds"], state.get("policy_rules", []), state.get("excluded_indices"))
    return {"metrics": m, "audit_log": _log(state, "analytics_agent", "Computed deterministic metrics.")}


def judgement_node(state: AgentState) -> AgentState:
    rows = state["metrics"]["judgement_table"]
    highs = [r for r in rows if r["rating"] == "HIGH"]
    meds = [r for r in rows if r["rating"] == "MEDIUM"]
    posture = "CRITICAL" if len(highs) >= 3 else ("HIGH" if len(highs) >= 1 else ("MODERATE" if len(meds) >= 2 else "LOW"))
    findings = [f"{r['control']}: {r['current']} ({r['rating']}) — {r['evidence']}" for r in (highs + meds)[:3]]
    return {"judgement": {"overall_posture": posture, "top_findings": findings, "high_count": len(highs), "medium_count": len(meds)}, "audit_log": _log(state, "judgement_agent", f"Posture: {posture}")}


def validator_node(state: AgentState) -> AgentState:
    val = validate_outputs(state["metrics"], state["ground_truth"], state["judgement"])
    retries = state.get("retry_count", 0) + (1 if val["overall_status"] == "FAIL" else 0)
    return {"validation": val, "retry_count": retries, "audit_log": _log(state, "validator_agent", f"Validation: {val['overall_status']}")}


def _route_after_validation(state: AgentState) -> str:
    if state.get("validation", {}).get("overall_status") == "PASS": return "end"
    return "retry" if state.get("retry_count", 0) < 2 else "end"


def build_prep_graph():
    g = StateGraph(AgentState)
    g.add_node("profiler", profiler_node)
    g.add_node("policy_agent", policy_agent_node)
    g.add_node("scope_parser_agent", scope_parser_node)
    g.add_node("ground_truth_builder", ground_truth_node)
    g.set_entry_point("profiler")
    g.add_edge("profiler", "policy_agent")
    g.add_edge("policy_agent", "scope_parser_agent")
    g.add_edge("scope_parser_agent", "ground_truth_builder")
    g.add_edge("ground_truth_builder", END)
    return g.compile()


def build_analytics_graph():
    g = StateGraph(AgentState)
    g.add_node("analytics_agent", analytics_node)
    g.add_node("judgement_agent", judgement_node)
    g.add_node("validator_agent", validator_node)
    g.set_entry_point("analytics_agent")
    g.add_edge("analytics_agent", "judgement_agent")
    g.add_edge("judgement_agent", "validator_agent")
    g.add_conditional_edges("validator_agent", _route_after_validation, {"retry": "analytics_agent", "end": END})
    return g.compile()
