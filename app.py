import json
import sqlite3
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl Analytics", page_icon="🦉", layout="wide")

@st.cache_data
def load_data():
    conn = sqlite3.connect("output/zippto.db")
    orders = pd.read_sql_query("""
        SELECT o.*, c.rider_cost_per_order, e.experiment_group
        FROM orders_delivered o
        JOIN cost_rider_by_hour c ON o.hour_ist = c.hour
        LEFT JOIN experiment_assignment e ON o.customer_id = e.customer_id
    """, conn)
    stores = pd.read_sql_query("SELECT * FROM stores", conn)
    conn.close()
    with open("input/cost_sheet.json") as f:
        cost = json.load(f)
    orders["net_revenue"] = cost["gross_margin_on_goods"] * (orders["gmv"] - orders["discount"]) + orders["delivery_fee"]
    orders["cm_before_store"] = orders["net_revenue"] - orders["rider_cost_per_order"] - cost["packaging_cost_per_order"]
    orders["is_ontime"] = (orders["delivered_minutes"] <= orders["promised_minutes"]).astype(int)
    orders["hour_band"] = orders["hour_ist"].apply(
        lambda h: "00:00-04:00 (Night)" if 0 <= h <= 3 else ("22:00-06:00 (Shoulder)" if h in (4, 5, 22, 23) else "06:00-22:00 (Day)")
    )
    return orders, stores, cost

orders, stores, cost = load_data()

st.title("🦉 Zippto Night Owl — Operations, Unit Economics & Experiment Dashboard")

# Sidebar Filters (M5)
st.sidebar.header("Filters")
since_launch_only = st.sidebar.checkbox("Since Launch Only (>= 2026-09-28)", value=True)
cities = st.sidebar.multiselect("City", sorted(orders["city"].unique()), default=sorted(orders["city"].unique()))
hour_bands = st.sidebar.multiselect("Hour Band", ["00:00-04:00 (Night)", "22:00-06:00 (Shoulder)", "06:00-22:00 (Day)"], default=["00:00-04:00 (Night)", "22:00-06:00 (Shoulder)", "06:00-22:00 (Day)"])
weeks = st.sidebar.multiselect("Week Start", sorted(orders["week_start"].unique()), default=sorted(orders["week_start"].unique()))
exp_groups = st.sidebar.multiselect("Experiment Group", ["control", "free_delivery"], default=["control", "free_delivery"])

df = orders[
    (orders["city"].isin(cities)) &
    (orders["hour_band"].isin(hour_bands)) &
    (orders["week_start"].isin(weeks)) &
    (orders["experiment_group"].isin(exp_groups))
].copy()
if since_launch_only:
    df = df[df["since_launch"] == 1]

# KPI Row
total_orders = len(df)
total_gmv = df["gmv"].sum()
net_gmv = df["net_gmv"].sum()
aov = df["gmv"].mean() if total_orders > 0 else 0.0
ontime_pct = df["is_ontime"].mean() * 100 if total_orders > 0 else 0.0
cust_counts = df.groupby("customer_id")["order_id"].count()
repeat_rate = (cust_counts >= 2).mean() * 100 if len(cust_counts) > 0 else 0.0

# Night store cost allocation for filtered night orders
n_days = df["date_ist"].nunique() if since_launch_only else df[df["since_launch"] == 1]["date_ist"].nunique()
n_night_stores = stores[(stores["city"].isin(cities)) & (stores["night_enabled"] == 1)].shape[0]
night_store_cost_total = n_days * n_night_stores * cost["night_store_cost_per_store_per_night_inr"] if "00:00-04:00 (Night)" in hour_bands else 0.0
cm_per_order = (df["cm_before_store"].sum() - night_store_cost_total) / total_orders if total_orders > 0 else 0.0

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Delivered Orders", f"{total_orders:,}")
k2.metric("Net GMV (₹)", f"₹{net_gmv:,.0f}")
k3.metric("AOV (₹)", f"₹{aov:,.2f}")
k4.metric("CM / Order (₹)", f"₹{cm_per_order:,.2f}")
k5.metric("Repeat Rate", f"{repeat_rate:.1f}%")
k6.metric("On-Time %", f"{ontime_pct:.1f}%")

tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 Unit Economics & Drill-Down", "🧪 Experiment Readout", "📈 Weekly Trends & Forecast", "💬 Ask the Data", "🏗️ System Design & Simulator"])

with tab1:
    c1, c2 = st.columns(2)
    with c1:
        city_agg = df.groupby("city", as_index=False).agg(orders=("order_id", "count"), net_gmv=("net_gmv", "sum"), cm_before=("cm_before_store", "mean"))
        fig_city = px.bar(city_agg, x="city", y="orders", color="cm_before", title="Orders & CM (Before Store Cost) by City", color_continuous_scale="RdYlGn")
        st.plotly_chart(fig_city, use_container_width=True)
    with c2:
        hr_agg = df.groupby("hour_ist", as_index=False).agg(orders=("order_id", "count"), cm_before=("cm_before_store", "mean"))
        fig_hr = px.bar(hr_agg, x="hour_ist", y="orders", color="cm_before", title="Hourly Order Volume & CM (Before Store Cost)", color_continuous_scale="RdYlGn")
        st.plotly_chart(fig_hr, use_container_width=True)
    if len(city_agg) > 0:
        top_city = city_agg.sort_values("orders", ascending=False).iloc[0]
        peak_hr = hr_agg.sort_values("orders", ascending=False).iloc[0]
        st.info(f"**Live Takeaway:** In the current selection (**{total_orders:,}** orders), **{top_city['city']}** leads volume with **{int(top_city['orders']):,}** orders (₹{top_city['cm_before']:.2f} CM/order before store cost). Peak demand occurs at **Hour {int(peak_hr['hour_ist']):02d}:00 IST** (**{int(peak_hr['orders']):,}** orders), and overall CM/order after store costs is **₹{cm_per_order:,.2f}**.")

with tab2:
    night_df = df[df["is_night"] == 1]
    if len(night_df) > 0:
        wk_exp = night_df.groupby(["week_start", "experiment_group"], as_index=False).agg(orders=("order_id", "count"))
        fig_exp = px.line(wk_exp, x="week_start", y="orders", color="experiment_group", markers=True, title="Weekly Night Orders by Experiment Group (Novelty Effect)")
        st.plotly_chart(fig_exp, use_container_width=True)
        fd_cnt = int((night_df["experiment_group"] == "free_delivery").sum())
        ct_cnt = int((night_df["experiment_group"] == "control").sum())
        diff_pct = ((fd_cnt - ct_cnt) / ct_cnt * 100) if ct_cnt > 0 else 0.0
        st.info(f"**Live Takeaway:** Across the filtered night selection, **free_delivery** placed **{fd_cnt:,}** orders vs. **{ct_cnt:,}** in **control** (**{diff_pct:+.1f}%** raw order difference). Watch the gap narrow week-over-week—a classic novelty decay.")
    else:
        st.info("Select Night hour band (00:00-04:00) to view experiment readout.")

with tab3:
    wk_tot = df.groupby("week_start", as_index=False).agg(orders=("order_id", "count"), net_gmv=("net_gmv", "sum"))
    fig_wk = px.line(wk_tot, x="week_start", y="orders", markers=True, title="Weekly Delivered Orders")
    st.plotly_chart(fig_wk, use_container_width=True)
    if len(wk_tot) >= 2:
        first_w, last_w = wk_tot.iloc[0], wk_tot.iloc[-1]
        chg_pct = ((last_w["orders"] - first_w["orders"]) / first_w["orders"] * 100) if first_w["orders"] > 0 else 0.0
        st.info(f"**Live Takeaway:** Weekly volume moved from **{int(first_w['orders']):,}** orders ({first_w['week_start']}) to **{int(last_w['orders']):,}** orders ({last_w['week_start']}), a **{chg_pct:+.1f}%** change over the selected window.")

with tab4:
    st.subheader("💬 Ask the Data — SQL Generator & Live Query Runner")
    st.caption("Select one of the 12 pre-fed business questions or type any custom question to generate and run SQL against `zippto.db`.")

    PREFED_SQL = {
        "Q1: Delivered orders after cleaning (all 16 weeks)": """SELECT COUNT(*) AS delivered_orders FROM orders_delivered;""",
        "Q2: Net GMV by city since launch (ranked)": """SELECT city, ROUND(SUM(gmv), 2) AS gross_gmv, ROUND(SUM(refund_gmv), 2) AS refunds, ROUND(SUM(net_gmv), 2) AS net_gmv
FROM orders_delivered
WHERE since_launch = 1
GROUP BY city
ORDER BY net_gmv DESC;""",
        "Q3: Share of orders since launch that are night orders (%)": """SELECT COUNT(*) AS total_orders,
       SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS night_orders,
       ROUND(100.0 * SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
FROM orders_delivered
WHERE since_launch = 1;""",
        "Q4: Average order value (GMV) of night vs day orders since launch": """SELECT CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
       COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov_gmv
FROM orders_delivered
WHERE since_launch = 1
GROUP BY is_night;""",
        "Q5: On-time % for night vs day orders since launch": """SELECT CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
       COUNT(*) AS orders,
       SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS ontime_orders,
       ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 2) AS ontime_pct
FROM orders_delivered
WHERE since_launch = 1
GROUP BY is_night;""",
        "Q6: Contribution margin per order (night vs day since launch)": """WITH order_econ AS (
    SELECT o.is_night,
           (0.22 * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
           c.rider_cost_per_order AS rider_cost,
           7.0 AS pkg_cost
    FROM orders_delivered o
    JOIN cost_rider_by_hour c ON o.hour_ist = c.hour
    WHERE o.since_launch = 1
)
SELECT CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
       COUNT(*) AS orders,
       ROUND(AVG(net_revenue), 2) AS avg_net_rev,
       ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
       ROUND(AVG(pkg_cost), 2) AS avg_pkg_cost,
       ROUND(CASE WHEN is_night = 1 THEN 2060800.0 / COUNT(*) ELSE 0.0 END, 2) AS avg_night_store_cost,
       ROUND(AVG(net_revenue - rider_cost - pkg_cost) - CASE WHEN is_night = 1 THEN 2060800.0 / COUNT(*) ELSE 0.0 END, 2) AS cm_per_order
FROM order_econ
GROUP BY is_night;""",
        "Q7: City with most negative CM per night order": """WITH night_stores AS (
    SELECT city, COUNT(*) AS n_stores FROM stores WHERE night_enabled = 1 GROUP BY city
),
city_econ AS (
    SELECT o.city, COUNT(*) AS night_orders,
           SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee - c.rider_cost_per_order - 7.0) AS cm_before_store
    FROM orders_delivered o
    JOIN cost_rider_by_hour c ON o.hour_ist = c.hour
    WHERE o.since_launch = 1 AND o.is_night = 1
    GROUP BY o.city
)
SELECT e.city, e.night_orders,
       ROUND((e.cm_before_store - (ns.n_stores * 56 * 2300.0)) / e.night_orders, 2) AS cm_per_night_order
FROM city_econ e
JOIN night_stores ns ON e.city = ns.city
ORDER BY cm_per_night_order ASC;""",
        "Q8: Night repeat rate since launch (2+ night orders)": """WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT COUNT(*) AS night_customers,
       SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
       ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct
FROM cust_night;""",
        "Q9: Refund rate (refunded GMV as % of GMV) since launch": """SELECT CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
       ROUND(SUM(gmv), 2) AS gross_gmv,
       ROUND(ABS(SUM(refund_gmv)), 2) AS refunded_gmv,
       ROUND(100.0 * ABS(SUM(refund_gmv)) / SUM(gmv), 2) AS refund_rate_pct
FROM orders_delivered
WHERE since_launch = 1
GROUP BY is_night;""",
        "Q12: Experiment night orders per assigned user & lift": """WITH night_by_user AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT e.experiment_group,
       COUNT(DISTINCT e.customer_id) AS assigned_users,
       COALESCE(SUM(n.night_orders), 0) AS total_night_orders,
       ROUND(1.0 * COALESCE(SUM(n.night_orders), 0) / COUNT(DISTINCT e.customer_id), 4) AS night_orders_per_user
FROM experiment_assignment e
LEFT JOIN night_by_user n ON e.customer_id = n.customer_id
GROUP BY e.experiment_group;""",
        "Bonus: Weekend vs Weekday Night Demand": """SELECT CASE WHEN strftime('%w', date_ist) IN ('0', '5', '6') THEN 'Weekend (Fri-Sun)' ELSE 'Weekday (Mon-Thu)' END AS day_type,
       COUNT(DISTINCT date_ist) AS nights,
       COUNT(*) AS night_orders,
       ROUND(1.0 * COUNT(*) / COUNT(DISTINCT date_ist), 1) AS orders_per_night
FROM orders_delivered
WHERE since_launch = 1 AND is_night = 1
GROUP BY day_type;""",
        "Bonus: On-Time vs Late Night Refund Rate": """SELECT CASE WHEN delivered_minutes <= promised_minutes THEN 'On-Time' ELSE 'Late' END AS sla_status,
       COUNT(*) AS orders,
       ROUND(SUM(gmv), 2) AS gross_gmv,
       ROUND(ABS(SUM(refund_gmv)), 2) AS refunded_gmv,
       ROUND(100.0 * ABS(SUM(refund_gmv)) / SUM(gmv), 2) AS refund_rate_pct
FROM orders_delivered
WHERE since_launch = 1 AND is_night = 1
GROUP BY sla_status;""",
        "Bonus: Customer Tenure vs Night Adoption": """SELECT CASE WHEN c.signup_date >= '2026-09-28' THEN 'New (Post-Launch)' ELSE 'Existing (Pre-Launch)' END AS cohort,
       COUNT(DISTINCT o.customer_id) AS night_customers,
       COUNT(*) AS night_orders
FROM orders_delivered o
JOIN customers c ON o.customer_id = c.customer_id
WHERE o.since_launch = 1 AND o.is_night = 1
GROUP BY cohort;"""
    }

    def generate_custom_sql(question: str) -> str:
        ql = question.lower()
        # Determine metric
        select_cols = ["COUNT(*) AS orders"]
        if "gmv" in ql or "revenue" in ql or "sales" in ql:
            select_cols.append("ROUND(SUM(o.gmv), 2) AS gross_gmv")
            select_cols.append("ROUND(SUM(o.net_gmv), 2) AS net_gmv")
        if "aov" in ql or "average order" in ql:
            select_cols.append("ROUND(AVG(o.gmv), 2) AS aov")
        if "discount" in ql or "promo" in ql:
            select_cols.append("ROUND(SUM(o.discount), 2) AS total_discount")
        if "on-time" in ql or "ontime" in ql or "late" in ql or "delivery time" in ql:
            select_cols.append("ROUND(100.0 * SUM(CASE WHEN o.delivered_minutes <= o.promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 2) AS ontime_pct")
        if "refund" in ql:
            select_cols.append("ROUND(ABS(SUM(o.refund_gmv)), 2) AS refunded_gmv")
            select_cols.append("ROUND(100.0 * ABS(SUM(o.refund_gmv)) / NULLIF(SUM(o.gmv), 0), 2) AS refund_rate_pct")
        if "margin" in ql or "cm" in ql or "profit" in ql:
            select_cols.append("ROUND(AVG(0.22 * (o.gmv - o.discount) + o.delivery_fee - c.rider_cost_per_order - 7.0), 2) AS avg_cm_before_store")

        # Determine GROUP BY
        group_cols = []
        if "city" in ql or "cities" in ql:
            group_cols.append("o.city")
        if "week" in ql:
            group_cols.append("o.week_start")
        if "hour" in ql:
            group_cols.append("o.hour_ist")
        if "store" in ql:
            group_cols.append("o.store_id")
        if "promo" in ql:
            group_cols.append("o.promo_code")
        if "experiment" in ql or "group" in ql or "control" in ql or "free delivery" in ql:
            group_cols.append("e.experiment_group")
        if "night" in ql and "day" in ql:
            group_cols.append("CASE WHEN o.is_night = 1 THEN 'Night' ELSE 'Day' END AS period")

        # Determine WHERE
        where_clauses = []
        if "since launch" in ql or "post launch" in ql or "after launch" in ql:
            where_clauses.append("o.since_launch = 1")
        if "night" in ql and "day" not in ql:
            where_clauses.append("o.is_night = 1")
        elif "day" in ql and "night" not in ql:
            where_clauses.append("o.is_night = 0")
        for c_name in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
            if c_name.lower() in ql:
                where_clauses.append(f"o.city = '{c_name}'")

        join_sql = "JOIN cost_rider_by_hour c ON o.hour_ist = c.hour"
        if "e.experiment_group" in group_cols:
            join_sql += "\nLEFT JOIN experiment_assignment e ON o.customer_id = e.customer_id"

        sel_str = ", ".join(group_cols + select_cols)
        where_str = f"\nWHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        grp_clean = [g.split(" AS ")[0] for g in group_cols]
        grp_str = f"\nGROUP BY {', '.join(grp_clean)}" if grp_clean else ""
        ord_str = f"\nORDER BY {grp_clean[0]} ASC" if grp_clean else ""
        return f"SELECT {sel_str}\nFROM orders_delivered o\n{join_sql}{where_str}{grp_str}{ord_str}\nLIMIT 100;"

    mode = st.radio("Choose mode:", ["Pre-fed Business Questions", "Ask a Custom Question (Dynamic SQL)"], horizontal=True)
    if mode == "Pre-fed Business Questions":
        selected_q = st.selectbox("Select question:", list(PREFED_SQL.keys()))
        sql_to_run = PREFED_SQL[selected_q]
    else:
        custom_q = st.text_input("Ask any question (e.g., 'Show night orders, AOV, and on-time % by city since launch'):")
        sql_to_run = generate_custom_sql(custom_q) if custom_q else ""

    if sql_to_run:
        st.markdown("**Generated SQL Query:**")
        st.code(sql_to_run, language="sql")
        try:
            conn = sqlite3.connect("output/zippto.db")
            res_df = pd.read_sql_query(sql_to_run, conn)
            conn.close()
            st.markdown("**Query Output:**")
            st.dataframe(res_df, use_container_width=True)
        except Exception as e:
            st.error(f"SQL Execution Error: {e}")

with tab5:
    st.subheader("🎛️ Night Owl Breakeven & Pricing Simulator")
    s1, s2, s3 = st.columns(3)
    sim_store_cost = s1.slider("Night Store Fixed Cost (₹/store/night)", 500, 3500, 2300, step=100)
    sim_deliv_fee = s2.slider("Night Delivery Fee (₹/order)", 0, 50, 25, step=5)
    sim_rider_cost = s3.slider("Night Rider Cost (₹/order)", 30, 80, 58, step=2)

    night_base = df[df["is_night"] == 1]
    if len(night_base) > 0:
        avg_goods_margin = (0.22 * (night_base["gmv"] - night_base["discount"])).mean()
        cm_before_store_sim = avg_goods_margin + sim_deliv_fee - sim_rider_cost - cost["packaging_cost_per_order"]
        breakeven_orders = sim_store_cost / cm_before_store_sim if cm_before_store_sim > 0 else float("inf")
        c_sim1, c_sim2, c_sim3 = st.columns(3)
        c_sim1.metric("Simulated CM Before Store (₹/order)", f"₹{cm_before_store_sim:,.2f}")
        c_sim2.metric("Breakeven Orders / Store / Night", f"{breakeven_orders:,.1f}" if breakeven_orders != float("inf") else "Never (CM ≤ 0)")
        actual_orders_per_store_night = len(night_base) / max(1, (n_days * max(1, n_night_stores)))
        c_sim3.metric("Actual Orders / Store / Night", f"{actual_orders_per_store_night:,.1f}")
    else:
        st.info("Select the Night hour band in the sidebar to run the breakeven simulator.")

    st.divider()
    st.subheader("🏗️ Production System Design (Fixing the Dual-Write & Timezone Bug)")
    st.markdown("""
    **Root Cause in Current Architecture:**
    - `app` (IST) and `legacy_pos` (UTC) dual-write orders independently, causing **3,685+ duplicate `(order_id, status)` rows** with inconsistent city casing (`BLR`, `mumbai`) and mixed timezones around the `00:00–04:00 IST` boundary.
    - `REFUNDED` events create separate `-R` rows instead of updating an immutable order-ledger state.

    **Target Production Architecture:**
    1. **Ingestion & Idempotency:** Route both `app` and `legacy_pos` through a unified **API Gateway → Kafka (`orders.raw`)** with an idempotency key on `(order_id, status)` to drop cross-system duplicates at ingestion.
    2. **Canonical Normalization (Stream / dbt):** Enforce **UTC-everywhere** in storage (`TIMESTAMP WITH TIME ZONE`), convert to `Asia/Kolkata` only at the semantic/BI layer, and map `city` via a strict enum/dimension lookup.
    3. **Dynamic Night Pricing Service:** Replace flat `free_delivery` with a **margin-aware pricing microservice** that gates free delivery by store-night utilization (e.g., only when a store's night orders exceed breakeven).
    """)
