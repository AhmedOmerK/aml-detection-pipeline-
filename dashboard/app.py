import os
import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine

st.set_page_config(
    page_title="AML Detection Dashboard",
    page_icon="🔍",
    layout="wide",
)

DB_URL = "postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}".format(
    host     = os.getenv("AML_DB_HOST",     "localhost"),
    port     = os.getenv("AML_DB_PORT",     "5432"),
    dbname   = os.getenv("AML_DB_NAME",     "aml_db"),
    user     = os.getenv("AML_DB_USER",     "aml_user"),
    password = os.getenv("AML_DB_PASSWORD", "aml_password"),
)

@st.cache_resource
def get_engine():
    return create_engine(DB_URL)

def query(sql: str) -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(sql, conn)


st.title("AML Detection Pipeline")
st.caption("Live fraud alert monitoring — powered by PostgreSQL + dbt")

st.divider()

# --- Metrics Row ---
overview = query("""
    SELECT
        (SELECT COUNT(*)                       FROM transactions)              AS total_transactions,
        (SELECT COUNT(*)                       FROM fraud_alerts)              AS total_alerts,
        (SELECT COUNT(DISTINCT transaction_id) FROM fraud_alerts)              AS flagged_transactions,
        (SELECT ROUND(AVG(risk_score)::NUMERIC, 3) FROM fraud_alerts)         AS avg_risk_score
""").iloc[0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Transactions",   f"{int(overview.total_transactions):,}")
c2.metric("Fraud Alerts",         f"{int(overview.total_alerts):,}")
c3.metric("Flagged Transactions", f"{int(overview.flagged_transactions):,}")
c4.metric("Avg Risk Score",       f"{float(overview.avg_risk_score):.3f}")

RULE_LABELS = {
    "velocity_5_in_10min": "Velocity (5 in 10 min)",
    "amount_3x_avg":       "Amount (3× User Avg)",
    "high_risk_merchant":  "High-Risk Merchant",
}

st.divider()

# --- Row 1: Alerts by Rule + Alerts by Merchant Category ---
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Alerts by Detection Rule")
    by_rule = query("""
        SELECT rule_triggered, COUNT(*) AS alert_count
        FROM   fraud_alerts
        GROUP  BY rule_triggered
        ORDER  BY alert_count DESC
    """)
    RULE_LABELS = {
        "velocity_5_in_10min": "Velocity (5 in 10 min)",
        "amount_3x_avg":       "Amount (3× User Avg)",
        "high_risk_merchant":  "High-Risk Merchant",
    }
    by_rule["rule_triggered"] = by_rule["rule_triggered"].map(RULE_LABELS).fillna(by_rule["rule_triggered"])
    fig = px.bar(by_rule, x="rule_triggered", y="alert_count",
                 labels={"rule_triggered": "Rule", "alert_count": "Alerts"},
                 color="rule_triggered", color_discrete_sequence=px.colors.qualitative.Pastel)
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

with col_right:
    st.subheader("Alerts by Merchant Category")
    by_cat = query("""
        SELECT m.category, COUNT(fa.alert_id) AS alert_count
        FROM   fraud_alerts fa
        JOIN   transactions  t ON t.transaction_id = fa.transaction_id
        JOIN   merchants     m ON m.merchant_id    = t.merchant_id
        GROUP  BY m.category
        ORDER  BY alert_count DESC
    """)
    fig = px.bar(by_cat, x="category", y="alert_count",
                 labels={"category": "Category", "alert_count": "Alerts"},
                 color="alert_count", color_continuous_scale="Blues")
    fig.update_layout(coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

# --- Row 2: Daily Alert Volume ---
st.subheader("Daily Alert Volume")
daily = query("""
    SELECT DATE_TRUNC('day', t.timestamp) AS day, COUNT(fa.alert_id) AS alert_count
    FROM   fraud_alerts fa
    JOIN   transactions  t ON t.transaction_id = fa.transaction_id
    GROUP  BY 1
    ORDER  BY 1
""")
daily["day"] = pd.to_datetime(daily["day"])
fig = px.area(daily, x="day", y="alert_count",
              labels={"day": "Date", "alert_count": "Alerts"})
fig.update_traces(line_color="#636EFA", fillcolor="rgba(99,110,250,0.15)")
st.plotly_chart(fig, use_container_width=True)

# --- Row 3: Risk Score Distribution + Alert Status ---
col_left2, col_right2 = st.columns(2)

with col_left2:
    st.subheader("Risk Score Distribution")
    scores = query("SELECT rule_triggered, risk_score FROM fraud_alerts")
    scores["rule_triggered"] = scores["rule_triggered"].map(RULE_LABELS).fillna(scores["rule_triggered"])
    fig = px.histogram(scores, x="risk_score", color="rule_triggered", barmode="overlay",
                       nbins=25, opacity=0.7,
                       labels={"risk_score": "Risk Score", "rule_triggered": "Rule"})
    st.plotly_chart(fig, use_container_width=True)

with col_right2:
    st.subheader("Alert Status Breakdown")
    statuses = query("SELECT status, COUNT(*) AS count FROM fraud_alerts GROUP BY status")
    fig = px.pie(statuses, names="status", values="count",
                 color_discrete_sequence=px.colors.qualitative.Pastel)
    st.plotly_chart(fig, use_container_width=True)

# --- Row 4: Top Flagged Users ---
st.subheader("Top 10 Flagged Users")
top_users = query("""
    SELECT
        u.user_id,
        u.name,
        COUNT(fa.alert_id)                        AS total_alerts,
        ROUND(AVG(fa.risk_score)::NUMERIC, 3)     AS avg_risk_score,
        COUNT(DISTINCT fa.rule_triggered)          AS rules_triggered
    FROM   fraud_alerts fa
    JOIN   transactions  t ON t.transaction_id = fa.transaction_id
    JOIN   users         u ON u.user_id        = t.user_id
    GROUP  BY u.user_id, u.name
    ORDER  BY total_alerts DESC
    LIMIT  10
""")
st.dataframe(top_users, use_container_width=True, hide_index=True)
