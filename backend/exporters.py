from __future__ import annotations

import io
import csv
from typing import Any, Dict
import openpyxl
from openpyxl.styles import Font, PatternFill


def build_excel_audit_pack(session: Dict[str, Any]) -> bytes:
    wb = openpyxl.Workbook()
    header_fill = PatternFill("solid", fgColor="1A1A2E")
    header_font = Font(color="FFFFFF", bold=True)

    ws_sum = wb.active
    ws_sum.title = "Summary"
    ws_sum.append(["Metric", "Value", "Source"])
    for c in ws_sum[1]: c.fill, c.font = header_fill, header_font
    entity = session.get("entity_label", "Company A")
    kpis = session.get("metrics", {}).get("kpis", {})
    src = session.get("metrics", {}).get("source_tag", "[Upload]")
    ws_sum.append(["Entity", entity, "User Input"])
    ws_sum.append(["Overall Risk Posture", session.get("judgement", {}).get("overall_posture", "N/A"), "Judgement Agent"])
    for k, v in kpis.items(): ws_sum.append([k, v, src])

    ws_anom = wb.create_sheet("Anomalies")
    ws_anom.append(["Row", "Order ID", "Customer", "Amount", "Reasons", "Source Tag"])
    for c in ws_anom[1]: c.fill, c.font = header_fill, header_font
    for a in session.get("metrics", {}).get("anomalies", []):
        ws_anom.append([a["row_index"], a["order_id"], a["customer"], a["amount"], a["reasons"], a["source_tag"]])

    ws_ctrl = wb.create_sheet("Control Testing")
    ws_ctrl.append(["Control / Factor", "Current Period", "Prior Period", "Variance", "Risk Rating", "Evidence & Source"])
    for c in ws_ctrl[1]: c.fill, c.font = header_fill, header_font
    for r in session.get("metrics", {}).get("judgement_table", []):
        ws_ctrl.append([r["control"], r["current"], r["prior"], r["variance"], r["rating"], r["evidence"]])

    ws_lin = wb.create_sheet("Lineage")
    ws_lin.append(["Key", "Value", "Source", "Confidence", "Status"])
    for c in ws_lin[1]: c.fill, c.font = header_fill, header_font
    for e in session.get("ground_truth", {}).get("entries", []):
        ws_lin.append([e["key"], str(e["value"]), e["source"], e["confidence"], e["status"]])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_exceptions_csv(session: Dict[str, Any]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["row_index", "order_id", "customer", "amount", "reasons", "source_tag"])
    for a in session.get("metrics", {}).get("anomalies", []):
        writer.writerow([a["row_index"], a["order_id"], a["customer"], a["amount"], a["reasons"], a["source_tag"]])
    return buf.getvalue().encode("utf-8")


def build_stakeholder_email(session: Dict[str, Any], config: Dict[str, Any]) -> Dict[str, str]:
    entity = session.get("entity_label", "Company A")
    prof = session.get("profile", {})
    period = f"{prof.get('period_start') or 'N/A'} to {prof.get('period_end') or 'N/A'}"
    kpis = session.get("metrics", {}).get("kpis", {})
    posture = session.get("judgement", {}).get("overall_posture", "MODERATE")
    findings = session.get("judgement", {}).get("top_findings", [])
    curr = prof.get("currency", "USD")
    findings_md = "\n".join(f"- {f}" for f in findings) if findings else "- No material exceptions identified."
    subject = config["email_template"]["subject"].format(entity_label=entity, period=period)
    body = (
        f"{config['email_template']['greeting']}\n\n"
        f"We completed the Sales Risk & Revenue Assurance review for {entity} covering {period}.\n\n"
        f"Overall Risk Posture: {posture}\n"
        f"Gross Sales: {curr} {kpis.get('gross_sales', 0):,.2f} | Net Sales: {curr} {kpis.get('net_sales', 0):,.2f}\n"
        f"Revenue at Risk: {curr} {kpis.get('revenue_at_risk', 0):,.2f} | Anomalies Flagged: {kpis.get('anomaly_count', 0)}\n"
        f"Control Pass Rate: {kpis.get('control_pass_rate', 0)}%\n\n"
        f"Key Findings:\n{findings_md}\n\n"
        f"{config['email_template']['closing']}"
    )
    return {"subject": subject, "body": body}
