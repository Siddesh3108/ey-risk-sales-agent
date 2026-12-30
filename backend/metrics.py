from __future__ import annotations

from typing import Any, Dict, List, Optional
import pandas as pd


def _to_numeric(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.replace(r"[^0-9.\-]", "", regex=True)
    return pd.to_numeric(cleaned, errors="coerce").fillna(0.0)


def compute_sales_risk_metrics(
    df: pd.DataFrame,
    filename: str,
    mapping: Dict[str, Optional[str]],
    thresholds: Dict[str, float],
    policy_rules: Optional[List[Dict[str, Any]]] = None,
    excluded_indices: Optional[List[int]] = None,
) -> Dict[str, Any]:
    work = df.copy()
    if excluded_indices:
        work = work.drop(index=[i for i in excluded_indices if i in work.index])

    n_rows = len(work)
    if n_rows == 0:
        raise ValueError("Dataset is empty after exclusions.")

    amt_col = mapping.get("amount")
    if not amt_col or amt_col not in work.columns:
        raise ValueError("Amount/Sales column is required. Override mapping in Data Profiling.")

    work["_amount"] = _to_numeric(work[amt_col])
    gross_sales = float(work.loc[work["_amount"] > 0, "_amount"].sum())

    disc_col = mapping.get("discount")
    discount_total = 0.0
    if disc_col and disc_col in work.columns:
        work["_discount"] = _to_numeric(work[disc_col]).abs()
        discount_total = float(work["_discount"].sum())
    discount_rate = (discount_total / gross_sales) if gross_sales > 0 else 0.0

    neg_mask = work["_amount"] < 0
    zero_mask = work["_amount"] == 0
    ret_col = mapping.get("return_flag")
    ret_flag_mask = pd.Series(False, index=work.index)
    if ret_col and ret_col in work.columns:
        ret_flag_mask = work[ret_col].astype(str).str.lower().str.contains("return|refund|credit|cancel|void|reversed", na=False)
    refund_mask = neg_mask | ret_flag_mask
    refund_value = float(work.loc[refund_mask, "_amount"].abs().sum())
    refund_rate = (refund_value / gross_sales) if gross_sales > 0 else 0.0

    net_sales = gross_sales - discount_total - refund_value

    id_col = mapping.get("order_id")
    dup_mask = pd.Series(False, index=work.index)
    if id_col and id_col in work.columns:
        dup_mask = work[id_col].duplicated(keep=False) & work[id_col].notna()
    dup_count = int(dup_mask.sum())
    dup_rate = dup_count / n_rows

    pos_amts = work["_amount"]
    mean_a, std_a = float(pos_amts.mean()), float(pos_amts.std(ddof=0) or 1.0)
    z_thresh = thresholds.get("outlier_z_threshold", 3.0)
    q1, q3 = float(pos_amts.quantile(0.25)), float(pos_amts.quantile(0.75))
    iqr = q3 - q1
    z_mask = ((pos_amts - mean_a).abs() / std_a) > z_thresh
    iqr_mask = (pos_amts > (q3 + 1.5 * iqr)) | (pos_amts < (q1 - 1.5 * iqr))
    outlier_mask = z_mask | iqr_mask
    outlier_count = int(outlier_mask.sum())

    date_col = mapping.get("date")
    cutoff_pct = 0.0
    cutoff_value = 0.0
    trend_series: List[Dict[str, Any]] = []
    pop_variance_pct = 0.0
    if date_col and date_col in work.columns:
        work["_date"] = pd.to_datetime(work[date_col], errors="coerce")
        valid = work.dropna(subset=["_date"])
        if not valid.empty:
            max_date = valid["_date"].max()
            cutoff_mask = valid["_date"] >= (max_date - pd.Timedelta(days=6))
            cutoff_value = float(valid.loc[cutoff_mask & (valid["_amount"] > 0), "_amount"].sum())
            cutoff_pct = (cutoff_value / gross_sales) if gross_sales > 0 else 0.0

            valid = valid.assign(_period=valid["_date"].dt.to_period("M").astype(str))
            grouped = valid.groupby("_period")["_amount"].sum().reset_index().sort_values("_period")
            for _, row in grouped.iterrows():
                trend_series.append({"period": row["_period"], "sales": round(float(row["_amount"]), 2)})
            if len(grouped) >= 2:
                prev_v = float(grouped.iloc[-2]["_amount"])
                curr_v = float(grouped.iloc[-1]["_amount"])
                pop_variance_pct = ((curr_v - prev_v) / abs(prev_v)) if prev_v != 0 else 0.0

    def top_share(col_key: str, top_n: int = 3):
        col = mapping.get(col_key)
        if not col or col not in work.columns or gross_sales <= 0:
            return 0.0, []
        grp = work.loc[work["_amount"] > 0].groupby(col)["_amount"].sum().sort_values(ascending=False)
        items = [{"name": str(k), "sales": round(float(v), 2), "share": round(float(v / gross_sales), 4)} for k, v in grp.head(8).items()]
        share = float(grp.head(top_n).sum() / gross_sales)
        return share, items

    top3_cust_share, top_customers = top_share("customer", 3)
    _, top_regions = top_share("region", 3)
    _, top_reps = top_share("rep", 3)

    app_col = mapping.get("approval_status")
    missing_approval_count = 0
    if app_col and app_col in work.columns:
        miss_app = work[app_col].isna() | work[app_col].astype(str).str.lower().str.contains("pending|missing|none|override|unapproved", na=False)
        missing_approval_count = int(miss_app.sum())

    anomaly_mask = dup_mask | outlier_mask | neg_mask | zero_mask
    anomalies_df = work.loc[anomaly_mask].head(100)
    anomalies: List[Dict[str, Any]] = []
    for idx, row in anomalies_df.iterrows():
        reasons = []
        if dup_mask.loc[idx]: reasons.append("Duplicate ID")
        if outlier_mask.loc[idx]: reasons.append("Outlier Amount")
        if neg_mask.loc[idx]: reasons.append("Negative Invoice")
        if zero_mask.loc[idx]: reasons.append("Zero-Price Invoice")
        anomalies.append({
            "row_index": int(idx) + 2,
            "order_id": str(row[id_col]) if id_col and id_col in work.columns else f"ROW-{int(idx)+2}",
            "customer": str(row[mapping["customer"]]) if mapping.get("customer") in work.columns else "Unknown",
            "amount": round(float(row["_amount"]), 2),
            "reasons": ", ".join(reasons),
            "source_tag": f"[{filename}, Row {int(idx)+2}]",
        })

    revenue_at_risk = round(float(work.loc[dup_mask | neg_mask | outlier_mask, "_amount"].abs().sum() + discount_total * 0.25), 2)

    def rate_risk(val: float, high: float, med: float) -> str:
        if val >= high: return "HIGH"
        if val >= med: return "MEDIUM"
        return "LOW"

    judgement_table = [
        {"control": "Top-3 Customer Concentration", "current": f"{top3_cust_share*100:.1f}%", "prior": "N/A", "variance": "—", "rating": rate_risk(top3_cust_share, thresholds["top3_customer_concentration_high"], thresholds["top3_customer_concentration_med"]), "evidence": f"[{filename}, Column: {mapping.get('customer') or 'N/A'}]"},
        {"control": "Cut-off Concentration (Final 7 Days)", "current": f"{cutoff_pct*100:.1f}%", "prior": "N/A", "variance": f"{cutoff_value:,.2f}", "rating": rate_risk(cutoff_pct, thresholds["cutoff_last_7d_high"], thresholds["cutoff_last_7d_med"]), "evidence": f"[{filename}, Column: {date_col or 'N/A'}]"},
        {"control": "Discount Leakage Rate", "current": f"{discount_rate*100:.1f}%", "prior": "N/A", "variance": f"{discount_total:,.2f}", "rating": rate_risk(discount_rate, thresholds["discount_leakage_high"], thresholds["discount_leakage_med"]), "evidence": f"[{filename}, Column: {disc_col or 'N/A'}]"},
        {"control": "Returns & Credit Note Rate", "current": f"{refund_rate*100:.1f}%", "prior": "N/A", "variance": f"{refund_value:,.2f}", "rating": rate_risk(refund_rate, thresholds["refund_rate_high"], thresholds["refund_rate_med"]), "evidence": f"[{filename}, Column: {ret_col or amt_col}]"},
        {"control": "Duplicate Transaction IDs", "current": f"{dup_count} ({dup_rate*100:.2f}%)", "prior": "0", "variance": f"+{dup_count}", "rating": rate_risk(dup_rate, thresholds["duplicate_rate_high"], 0.002), "evidence": f"[{filename}, Column: {id_col or 'N/A'}]"},
        {"control": "Statistical Deal-Size Outliers (Z/IQR)", "current": f"{outlier_count} txns", "prior": "N/A", "variance": f"{(outlier_count/n_rows)*100:.1f}% of rows", "rating": "HIGH" if outlier_count / n_rows >= 0.05 else ("MEDIUM" if outlier_count > 0 else "LOW"), "evidence": f"[{filename}, Column: {amt_col}]"},
        {"control": "Negative / Zero-Price Invoices", "current": f"{int(neg_mask.sum())} neg / {int(zero_mask.sum())} zero", "prior": "0", "variance": "—", "rating": "HIGH" if int(zero_mask.sum()) > 5 else ("MEDIUM" if int(neg_mask.sum() + zero_mask.sum()) > 0 else "LOW"), "evidence": f"[{filename}, Column: {amt_col}]"},
        {"control": "Missing Approvals / Overrides", "current": f"{missing_approval_count} txns", "prior": "N/A", "variance": "—", "rating": "HIGH" if missing_approval_count >= 10 else ("MEDIUM" if missing_approval_count > 0 else "LOW"), "evidence": f"[{filename}, Column: {app_col or 'N/A'}]"},
    ]

    pass_count = sum(1 for r in judgement_table if r["rating"] == "LOW")
    control_pass_rate = round((pass_count / len(judgement_table)) * 100, 1)

    return {
        "kpis": {
            "gross_sales": round(gross_sales, 2),
            "net_sales": round(net_sales, 2),
            "discount_total": round(discount_total, 2),
            "refund_value": round(refund_value, 2),
            "revenue_at_risk": revenue_at_risk,
            "anomaly_count": len(anomalies),
            "control_pass_rate": control_pass_rate,
            "pop_variance_pct": round(pop_variance_pct * 100, 2),
        },
        "concentrations": {"customers": top_customers, "regions": top_regions, "reps": top_reps},
        "trend": trend_series,
        "anomalies": anomalies,
        "judgement_table": judgement_table,
        "policy_flags": policy_rules or [],
        "source_tag": f"[{filename}, Rows 1-{n_rows}]",
    }
