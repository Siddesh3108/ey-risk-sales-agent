export interface SessionData {
  session_id: string;
  entity_label: string;
  filename: string;
  brief: string;
  profile: {
    filename: string; row_count: number; column_count: number; columns: string[];
    schema_mapping: Record<string, string | null>; mapping_confidence: Record<string, number>;
    currency: string; period_start: string | null; period_end: string | null;
    regions: string[]; product_lines: string[]; duplicate_rows: number; duplicate_order_ids: number;
    null_summary: Record<string, { null_count: number; null_pct: number }>;
    sample_rows: Record<string, string>[]; source_tag: string;
  };
  scope: {
    scope_objective: string; focus_areas: string[]; materiality_threshold: number;
    open_questions: string[]; options: { id: string; title: string; pros: string; cons: string }[];
  };
  ground_truth: {
    entries: { key: string; value: unknown; source: string; confidence: number; status: string }[];
    policy_rules: { rule: string; source: string }[]; needs_human_review: string[]; all_verified: boolean;
  };
  metrics: {
    kpis: { gross_sales: number; net_sales: number; discount_total: number; refund_value: number; revenue_at_risk: number; anomaly_count: number; control_pass_rate: number; pop_variance_pct: number; };
    concentrations: { customers: { name: string; sales: number; share: number }[]; regions: { name: string; sales: number; share: number }[]; reps: { name: string; sales: number; share: number }[]; };
    trend: { period: string; sales: number }[];
    anomalies: { row_index: number; order_id: string; customer: string; amount: number; reasons: string; source_tag: string }[];
    judgement_table: { control: string; current: string; prior: string; variance: string; rating: string; evidence: string }[];
    source_tag: string;
  } | null;
  judgement: { overall_posture: string; top_findings: string[]; high_count: number; medium_count: number } | null;
  validation: { overall_status: string; checks: { check: string; status: string; detail: string }[] } | null;
  audit_log: { agent: string; detail: string }[];
  approvals: { data_verified: boolean; scope_approved: boolean; selected_scope: string | null; judgement_reviewed: boolean; };
}
