from __future__ import annotations

import io
import re
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
import numpy as np

COLUMN_ALIASES: Dict[str, List[str]] = {
    "order_id": ["order_id", "ordernumber", "order_number", "invoice_id", "invoice_no", "txn_id", "transaction_id", "doc_no", "order_no", "bill_no"],
    "date": ["date", "orderdate", "order_date", "invoice_date", "txn_date", "transaction_date", "posting_date", "created_at", "sale_date"],
    "customer": ["customer", "customername", "customer_name", "client", "client_name", "account", "buyer", "customer_id", "party"],
    "amount": ["amount", "sales", "net_sales", "gross_sales", "gross_amount", "revenue", "total", "total_amount", "line_total", "invoice_amount", "value"],
    "discount": ["discount", "discount_amount", "discount_amt", "disc", "rebate", "discount_pct", "promo_discount"],
    "quantity": ["quantity", "quantityordered", "qty", "units", "volume"],
    "unit_price": ["unit_price", "priceeach", "price_each", "price", "rate", "selling_price", "list_price"],
    "region": ["region", "sales_region", "territory", "country", "state", "geo", "zone", "location", "branch"],
    "rep": ["rep", "sales_rep", "salesperson", "owner", "agent", "account_exec", "executive"],
    "product": ["product", "productline", "product_line", "productcode", "product_name", "sku", "item", "category", "service"],
    "return_flag": ["return_flag", "is_return", "returned", "refund", "credit_note", "status", "txn_type", "order_status"],
    "approval_status": ["approval_status", "approval_flag", "approved", "approver", "manual_override", "override_flag", "approval"],
}

CURRENCY_HINTS = {
    "$": "USD", "usd": "USD",
    "₹": "INR", "inr": "INR", "rs": "INR",
    "€": "EUR", "eur": "EUR",
    "£": "GBP", "gbp": "GBP",
}


def load_dataframe(file_bytes: bytes, filename: str) -> pd.DataFrame:
    ext = filename.lower().split(".")[-1]
    if ext == "csv":
        for enc in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                return pd.read_csv(io.BytesIO(file_bytes), encoding=enc)
            except Exception:
                continue
        raise ValueError("Unable to decode CSV file.")
    elif ext in ("xlsx", "xls"):
        return pd.read_excel(io.BytesIO(file_bytes), engine="openpyxl" if ext == "xlsx" else None)
    raise ValueError(f"Unsupported file type: .{ext}. Upload CSV or XLSX.")


def _normalize_col(col: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(col).strip().lower()).strip("_")


def detect_schema(df: pd.DataFrame) -> Tuple[Dict[str, Optional[str]], Dict[str, float]]:
    norm_to_orig = {_normalize_col(c): c for c in df.columns}
    mapping: Dict[str, Optional[str]] = {}
    confidence: Dict[str, float] = {}

    for canonical, aliases in COLUMN_ALIASES.items():
        best_col = None
        best_score = 0.0
        for norm, orig in norm_to_orig.items():
            if norm in aliases:
                best_col, best_score = orig, 0.98
                break
            for alias in aliases:
                if re.search(rf"(?:^|_){re.escape(alias)}(?:_|$)", norm):
                    score = 0.78 if len(alias) >= 4 else 0.55
                    if score > best_score:
                        best_col, best_score = orig, score
        mapping[canonical] = best_col
        confidence[canonical] = round(best_score, 2) if best_col else 0.0

    if not mapping["amount"]:
        num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if num_cols:
            best_num = max(num_cols, key=lambda c: df[c].abs().sum(skipna=True))
            mapping["amount"] = best_num
            confidence["amount"] = 0.52

    return mapping, confidence


def detect_currency(df: pd.DataFrame, brief: str = "", amount_col: Optional[str] = None) -> str:
    text = f"{brief} {' '.join(map(str, df.columns))}".lower()
    if amount_col and amount_col in df.columns:
        sample = " ".join(df[amount_col].head(10).astype(str).tolist()).lower()
        text = f"{sample} {text}"
    for hint, code in CURRENCY_HINTS.items():
        if hint in text:
            return code
    return "USD"


def profile_dataframe(
    df: pd.DataFrame,
    filename: str,
    brief: str = "",
    overrides: Optional[Dict[str, Optional[str]]] = None,
) -> Dict[str, Any]:
    mapping, confidence = detect_schema(df)
    if overrides:
        for k, v in overrides.items():
            if k in mapping and (v is None or v in df.columns):
                mapping[k] = v
                confidence[k] = 1.0 if v else 0.0

    null_summary = {
        c: {"null_count": int(df[c].isna().sum()), "null_pct": round(float(df[c].isna().mean() * 100), 2)}
        for c in df.columns
    }

    dup_rows = int(df.duplicated().sum())
    dup_ids = 0
    if mapping["order_id"] and mapping["order_id"] in df.columns:
        dup_ids = int(df[mapping["order_id"]].duplicated().sum())

    period_start, period_end = None, None
    if mapping["date"] and mapping["date"] in df.columns:
        parsed_dates = pd.to_datetime(df[mapping["date"]], errors="coerce")
        valid_dates = parsed_dates.dropna()
        if not valid_dates.empty:
            period_start = valid_dates.min().strftime("%Y-%m-%d")
            period_end = valid_dates.max().strftime("%Y-%m-%d")

    currency = detect_currency(df, brief, mapping["amount"])
    regions = df[mapping["region"]].dropna().astype(str).unique().tolist()[:15] if mapping["region"] and mapping["region"] in df.columns else []
    products = df[mapping["product"]].dropna().astype(str).unique().tolist()[:15] if mapping["product"] and mapping["product"] in df.columns else []
    sample_rows = df.head(8).fillna("").astype(str).to_dict(orient="records")

    return {
        "filename": filename,
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": list(df.columns),
        "schema_mapping": mapping,
        "mapping_confidence": confidence,
        "currency": currency,
        "period_start": period_start,
        "period_end": period_end,
        "regions": regions,
        "product_lines": products,
        "duplicate_rows": dup_rows,
        "duplicate_order_ids": dup_ids,
        "null_summary": null_summary,
        "sample_rows": sample_rows,
        "source_tag": f"[{filename}, Rows 1-{len(df)}]",
    }
