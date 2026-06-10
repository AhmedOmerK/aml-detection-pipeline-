import os
import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine, text

st.set_page_config(
    page_title="AML Detection Dashboard",
    page_icon="🔍",
    layout="wide",
)

def _get_cfg(key: str, fallback: str) -> str:
    """Read from Streamlit secrets if available, else fall back to env var."""
    try:
        return st.secrets[key]
    except (FileNotFoundError, KeyError):
        return os.getenv(key, fallback)

_password = _get_cfg("AML_DB_PASSWORD", "")
if not _password:
    raise EnvironmentError("AML_DB_PASSWORD is not set in secrets or environment.")

DB_URL = "postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}?sslmode=require".format(
    host     = _get_cfg("AML_DB_HOST", "localhost"),
    port     = _get_cfg("AML_DB_PORT", "5432"),
    dbname   = _get_cfg("AML_DB_NAME", "neondb"),
    user     = _get_cfg("AML_DB_USER", "neondb_owner"),
    password = _password,
)

RULE_LABELS = {
    "velocity_5_in_10min": "Velocity (5 in 10 min)",
    "amount_3x_avg":       "Amount (3× User Avg)",
    "high_risk_merchant":  "High-Risk Merchant",
}
RULE_LABELS_INV = {v: k for k, v in RULE_LABELS.items()}


@st.cache_resource
def get_engine():
    return create_engine(DB_URL, pool_pre_ping=True)

def query(sql: str) -> pd.DataFrame:
    """Run a read-only SQL query and return results as a DataFrame."""
    for attempt in range(3):
        try:
            with get_engine().connect() as conn:
                return pd.read_sql(text(sql), conn)
        except Exception as e:
            if attempt == 2:
                raise e

def execute(sql: str, params: dict) -> None:
    """Execute a write SQL statement with named parameters."""
    with get_engine().begin() as conn:
        conn.execute(text(sql), params)

def fmt_in(values: list) -> str:
    return "(" + ", ".join(f"'{v}'" for v in values) + ")"


# ── Sidebar filters ──────────────────────────────────────────────────────────
with st.sidebar:
    st.title("Filters")

    ts_range = query('SELECT MIN("timestamp")::date AS mn, MAX("timestamp")::date AS mx FROM transactions').iloc[0]
    date_from, date_to = st.date_input(
        "Date Range",
        value=(ts_range["mn"], ts_range["mx"]),
        min_value=ts_range["mn"],
        max_value=ts_range["mx"],
    )

    all_rules_display = list(RULE_LABELS.values())
    selected_rules_display = st.multiselect("Detection Rule", all_rules_display, default=all_rules_display)
    selected_rules = [RULE_LABELS_INV[r] for r in selected_rules_display] or list(RULE_LABELS.keys())

    all_cats = query("SELECT DISTINCT category FROM merchants ORDER BY category")["category"].tolist()
    selected_cats = st.multiselect("Merchant Category", all_cats, default=all_cats) or all_cats

    min_risk = st.slider("Min Risk Score", 0.0, 1.0, 0.0, step=0.05)

    st.divider()
    st.caption("Filters apply to all charts and the review panel.")

# Shared WHERE clause (values are from DB / controlled multiselects — not free text)
WHERE = f"""
    fa.rule_triggered IN {fmt_in(selected_rules)}
    AND fa.risk_score  >= {min_risk}
    AND t."timestamp"  BETWEEN '{date_from}' AND '{date_to} 23:59:59'
    AND m.category     IN {fmt_in(selected_cats)}
"""

BASE_JOIN = """
    FROM   fraud_alerts fa
    JOIN   transactions  t ON t.transaction_id = fa.transaction_id
    JOIN   merchants     m ON m.merchant_id    = t.merchant_id
    JOIN   users         u ON u.user_id        = t.user_id
"""


# ── Header ───────────────────────────────────────────────────────────────────
st.title("AML Detection Pipeline")
st.caption("Live fraud alert monitoring — powered by PostgreSQL + dbt")
st.divider()

# ── Metrics ──────────────────────────────────────────────────────────────────
overview = query(f"""
    SELECT
        COUNT(*)                        AS total_alerts,
        COUNT(DISTINCT fa.transaction_id) AS flagged_transactions,
        ROUND(AVG(fa.risk_score)::NUMERIC, 3) AS avg_risk_score,
        COUNT(*) FILTER (WHERE fa.status = 'confirmed_fraud')  AS confirmed,
        COUNT(*) FILTER (WHERE fa.status = 'false_positive')   AS false_positives
    {BASE_JOIN}
    WHERE {WHERE}
""").iloc[0]

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Fraud Alerts",          f"{int(overview.total_alerts):,}")
c2.metric("Flagged Transactions",  f"{int(overview.flagged_transactions):,}")
c3.metric("Avg Risk Score",        f"{float(overview.avg_risk_score):.3f}")
c4.metric("Confirmed Fraud",       f"{int(overview.confirmed):,}")
c5.metric("False Positives",       f"{int(overview.false_positives):,}")

st.divider()

# ── Row 1: Alerts by Rule + Alerts by Category ───────────────────────────────
col1, col2 = st.columns(2)

with col1:
    st.subheader("Alerts by Detection Rule")
    by_rule = query(f"""
        SELECT fa.rule_triggered, COUNT(*) AS alert_count
        {BASE_JOIN}
        WHERE {WHERE}
        GROUP BY fa.rule_triggered
        ORDER BY alert_count DESC
    """)
    by_rule["rule_triggered"] = by_rule["rule_triggered"].map(RULE_LABELS).fillna(by_rule["rule_triggered"])
    fig = px.bar(by_rule, x="rule_triggered", y="alert_count",
                 labels={"rule_triggered": "Rule", "alert_count": "Alerts"},
                 color="rule_triggered",
                 color_discrete_sequence=px.colors.qualitative.Pastel)
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

with col2:
    st.subheader("Alerts by Merchant Category")
    by_cat = query(f"""
        SELECT m.category, COUNT(fa.alert_id) AS alert_count
        {BASE_JOIN}
        WHERE {WHERE}
        GROUP BY m.category
        ORDER BY alert_count DESC
    """)
    fig = px.bar(by_cat, x="category", y="alert_count",
                 labels={"category": "Category", "alert_count": "Alerts"},
                 color="alert_count", color_continuous_scale="Blues")
    fig.update_layout(coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

# ── Row 2: Daily Volume ───────────────────────────────────────────────────────
st.subheader("Daily Alert Volume")
daily = query(f"""
    SELECT DATE_TRUNC('day', t."timestamp") AS day, COUNT(fa.alert_id) AS alert_count
    {BASE_JOIN}
    WHERE {WHERE}
    GROUP BY 1
    ORDER BY 1
""")
daily["day"] = pd.to_datetime(daily["day"])
fig = px.area(daily, x="day", y="alert_count",
              labels={"day": "Date", "alert_count": "Alerts"})
fig.update_traces(line_color="#636EFA", fillcolor="rgba(99,110,250,0.15)")
st.plotly_chart(fig, use_container_width=True)

# ── Row 3: Risk Score Distribution + Alert Status ─────────────────────────────
col3, col4 = st.columns(2)

with col3:
    st.subheader("Risk Score Distribution")
    scores = query(f"""
        SELECT fa.rule_triggered, fa.risk_score
        {BASE_JOIN}
        WHERE {WHERE}
    """)
    scores["rule_triggered"] = scores["rule_triggered"].map(RULE_LABELS).fillna(scores["rule_triggered"])
    fig = px.histogram(scores, x="risk_score", color="rule_triggered", barmode="overlay",
                       nbins=25, opacity=0.7,
                       labels={"risk_score": "Risk Score", "rule_triggered": "Rule"})
    st.plotly_chart(fig, use_container_width=True)

with col4:
    st.subheader("Alert Status Breakdown")
    statuses = query(f"""
        SELECT fa.status, COUNT(*) AS count
        {BASE_JOIN}
        WHERE {WHERE}
        GROUP BY fa.status
    """)
    fig = px.pie(statuses, names="status", values="count",
                 color_discrete_sequence=px.colors.qualitative.Pastel)
    st.plotly_chart(fig, use_container_width=True)

# ── Top Flagged Users ─────────────────────────────────────────────────────────
st.subheader("Top 10 Flagged Users")
top_users = query(f"""
    SELECT
        u.user_id,
        u.name,
        COUNT(fa.alert_id)                    AS total_alerts,
        ROUND(AVG(fa.risk_score)::NUMERIC, 3) AS avg_risk_score,
        COUNT(DISTINCT fa.rule_triggered)      AS rules_triggered
    {BASE_JOIN}
    WHERE {WHERE}
    GROUP BY u.user_id, u.name
    ORDER BY total_alerts DESC
    LIMIT 10
""")
st.dataframe(top_users, use_container_width=True, hide_index=True)

st.divider()

# ── Alert Review Panel ────────────────────────────────────────────────────────
st.subheader("Alert Review Panel")
st.caption("Update alert status directly. Click **Save Changes** to write back to the database.")

pending = query(f"""
    SELECT
        fa.alert_id,
        u.name          AS user,
        m.category,
        fa.rule_triggered,
        fa.risk_score,
        t.amount,
        fa.status
    {BASE_JOIN}
    WHERE {WHERE}
      AND fa.status = 'pending_review'
    ORDER BY fa.risk_score DESC
    LIMIT 200
""")
pending["rule_triggered"] = pending["rule_triggered"].map(RULE_LABELS).fillna(pending["rule_triggered"])

edited = st.data_editor(
    pending,
    column_config={
        "alert_id":   st.column_config.NumberColumn("Alert ID"),
        "risk_score": st.column_config.NumberColumn("Risk Score", format="%.3f"),
        "amount":     st.column_config.NumberColumn("Amount", format="$%.2f"),
        "status":     st.column_config.SelectboxColumn(
            "Status",
            options=["pending_review", "confirmed_fraud", "false_positive"],
            required=True,
        ),
    },
    disabled=["alert_id", "user", "category", "rule_triggered", "risk_score", "amount"],
    hide_index=True,
    use_container_width=True,
)

if st.button("Save Changes", type="primary"):
    original_status = pending.set_index("alert_id")["status"]
    edited_status   = edited.set_index("alert_id")["status"]
    changed = edited_status[edited_status != original_status].reset_index()

    if changed.empty:
        st.info("No changes to save.")
    else:
        for _, row in changed.iterrows():
            execute(
                "UPDATE fraud_alerts SET status = :status WHERE alert_id = :alert_id",
                {"status": row["status"], "alert_id": int(row["alert_id"])},
            )
        st.success(f"Updated {len(changed)} alert(s).")
        st.rerun()

st.divider()

# ── User / Case Lookup ────────────────────────────────────────────────────────
st.subheader("User & Case Lookup")
st.caption("Search for a specific user or alert ID to see their full history.")

search_col1, search_col2 = st.columns(2)

with search_col1:
    all_users = query("SELECT user_id, name FROM users ORDER BY name")
    all_users["label"] = all_users["name"] + " (ID: " + all_users["user_id"].astype(str) + ")"
    selected_label = st.selectbox("Search by User", ["— select a user —"] + all_users["label"].tolist())

with search_col2:
    alert_id_input = st.number_input("Search by Alert ID", min_value=1, step=1, value=1)
    lookup_alert = st.button("Look Up Alert")

# User profile
if selected_label != "— select a user —":
    uid = int(selected_label.split("ID: ")[1].rstrip(")"))

    user_stats = query(f"""
        SELECT
            COUNT(fa.alert_id)                    AS total_alerts,
            ROUND(AVG(fa.risk_score)::NUMERIC, 3) AS avg_risk_score,
            COUNT(DISTINCT fa.rule_triggered)      AS rules_triggered,
            COUNT(*) FILTER (WHERE fa.status = 'confirmed_fraud') AS confirmed,
            COUNT(*) FILTER (WHERE fa.status = 'false_positive')  AS false_positives
        FROM fraud_alerts fa
        JOIN transactions t ON t.transaction_id = fa.transaction_id
        WHERE t.user_id = {uid}
    """).iloc[0]

    st.markdown(f"#### {selected_label}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Alerts",     int(user_stats.total_alerts))
    m2.metric("Avg Risk Score",   float(user_stats.avg_risk_score))
    m3.metric("Confirmed Fraud",  int(user_stats.confirmed))
    m4.metric("False Positives",  int(user_stats.false_positives))

    user_alerts = query(f"""
        SELECT
            fa.alert_id,
            fa.rule_triggered,
            fa.risk_score,
            t.amount,
            m.category,
            t."timestamp",
            fa.status
        FROM fraud_alerts fa
        JOIN transactions t ON t.transaction_id = fa.transaction_id
        JOIN merchants    m ON m.merchant_id    = t.merchant_id
        WHERE t.user_id = {uid}
        ORDER BY fa.risk_score DESC
        LIMIT 100
    """)
    user_alerts["rule_triggered"] = user_alerts["rule_triggered"].map(RULE_LABELS).fillna(user_alerts["rule_triggered"])

    edited_user = st.data_editor(
        user_alerts,
        column_config={
            "risk_score": st.column_config.NumberColumn("Risk Score", format="%.3f"),
            "amount":     st.column_config.NumberColumn("Amount",     format="$%.2f"),
            "status":     st.column_config.SelectboxColumn(
                "Status",
                options=["pending_review", "confirmed_fraud", "false_positive"],
                required=True,
            ),
        },
        disabled=["alert_id", "rule_triggered", "risk_score", "amount", "category", "timestamp"],
        hide_index=True,
        use_container_width=True,
    )

    if st.button("Save User Alert Changes", type="primary"):
        orig = user_alerts.set_index("alert_id")["status"]
        edtd = edited_user.set_index("alert_id")["status"]
        changed = edtd[edtd != orig].reset_index()
        if changed.empty:
            st.info("No changes to save.")
        else:
            for _, row in changed.iterrows():
                execute(
                    "UPDATE fraud_alerts SET status = :status WHERE alert_id = :alert_id",
                    {"status": row["status"], "alert_id": int(row["alert_id"])},
                )
            st.success(f"Updated {len(changed)} alert(s).")
            st.rerun()

# Alert lookup
if lookup_alert:
    alert = query(f"""
        SELECT
            fa.alert_id,
            fa.rule_triggered,
            fa.risk_score,
            fa.status,
            t.transaction_id,
            t.amount,
            t."timestamp",
            t.is_fraud,
            u.name  AS user,
            m.name  AS merchant,
            m.category
        FROM fraud_alerts fa
        JOIN transactions t ON t.transaction_id = fa.transaction_id
        JOIN users        u ON u.user_id        = t.user_id
        JOIN merchants    m ON m.merchant_id    = t.merchant_id
        WHERE fa.alert_id = {int(alert_id_input)}
    """)

    if alert.empty:
        st.warning(f"Alert ID {int(alert_id_input)} not found.")
    else:
        row = alert.iloc[0]
        st.markdown(f"#### Alert #{int(row.alert_id)}")
        d1, d2, d3, d4 = st.columns(4)
        d1.metric("User",         row["user"])
        d2.metric("Merchant",     row["merchant"])
        d3.metric("Amount",       f"${float(row.amount):.2f}")
        d4.metric("Risk Score",   f"{float(row.risk_score):.3f}")

        d5, d6, d7, d8 = st.columns(4)
        d5.metric("Rule",         RULE_LABELS.get(row.rule_triggered, row.rule_triggered))
        d6.metric("Category",     row["category"])
        d7.metric("Status",       row["status"])
        d8.metric("Labelled Fraud", "Yes" if row.is_fraud else "No")
