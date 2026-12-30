from __future__ import annotations

from typing import Any, Dict, List


def validate_outputs(metrics: Dict[str, Any], ground_truth: Dict[str, Any], judgement: Dict[str, Any]) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []
    missing_sources = [r["control"] for r in metrics.get("judgement_table", []) if not r.get("evidence")]
    checks.append({"check": "Source Citation Coverage", "status": "PASS" if not missing_sources else "FAIL", "detail": "All controls have source tags." if not missing_sources else f"Missing: {missing_sources}"})
    k = metrics.get("kpis", {})
    arith_ok = k.get("net_sales", 0) <= k.get("gross_sales", 0) + 0.01
    checks.append({"check": "Arithmetic Consistency (Net <= Gross)", "status": "PASS" if arith_ok else "FAIL", "detail": f"Gross={k.get('gross_sales')}, Net={k.get('net_sales')}"})
    gt_ok = len(ground_truth.get("entries", [])) > 0
    checks.append({"check": "Ground Truth Lineage Present", "status": "PASS" if gt_ok else "FAIL", "detail": f"{len(ground_truth.get('entries', []))} lineage entries linked."})
    posture_ok = judgement.get("overall_posture") in ("LOW", "MODERATE", "HIGH", "CRITICAL")
    checks.append({"check": "Final Risk Posture Assigned", "status": "PASS" if posture_ok else "FAIL", "detail": f"Posture: {judgement.get('overall_posture')}"})
    return {"overall_status": "PASS" if all(c["status"] == "PASS" for c in checks) else "FAIL", "checks": checks}
