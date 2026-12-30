from __future__ import annotations

from typing import Any, Dict, List


def build_ground_truth(
    profile: Dict[str, Any],
    scope: Dict[str, Any],
    policy_rules: List[Dict[str, Any]],
    confidence_cutoff: float = 0.70,
) -> Dict[str, Any]:
    entries: List[Dict[str, Any]] = []
    needs_review: List[str] = []

    def add_entry(key: str, value: Any, source: str, confidence: float) -> None:
        status = "VERIFIED" if confidence >= confidence_cutoff and value is not None else "NEEDS_HUMAN_REVIEW"
        if status == "NEEDS_HUMAN_REVIEW":
            needs_review.append(key)
        entries.append({
            "key": key,
            "value": value,
            "source": source,
            "confidence": round(confidence, 2),
            "status": status,
        })

    fn = profile["filename"]
    add_entry("row_count", profile["row_count"], f"[{fn}, Rows 1-{profile['row_count']}]", 1.0)
    add_entry("currency", profile["currency"], f"[{fn} / Engagement Brief]", 0.90 if profile["currency"] else 0.50)
    add_entry("period_start", profile["period_start"], f"[{fn}, {profile['schema_mapping'].get('date') or 'N/A'}]", 0.95 if profile["period_start"] else 0.40)
    add_entry("period_end", profile["period_end"], f"[{fn}, {profile['schema_mapping'].get('date') or 'N/A'}]", 0.95 if profile["period_end"] else 0.40)

    for canonical in ("amount", "order_id", "date", "customer", "discount", "return_flag"):
        col = profile["schema_mapping"].get(canonical)
        conf = profile["mapping_confidence"].get(canonical, 0.0)
        add_entry(f"col_{canonical}", col, f"[{fn}, Column: {col or 'MISSING'}]", conf)

    add_entry(
        "materiality_threshold",
        scope.get("materiality_threshold"),
        "[Engagement Brief, Scope Parser]",
        0.85 if scope.get("materiality_threshold") is not None else 0.60,
    )

    return {
        "entries": entries,
        "policy_rules": policy_rules,
        "needs_human_review": needs_review,
        "all_verified": len(needs_review) == 0,
    }
