import json
import sqlite3
import pandas as pd

conn = sqlite3.connect("zippto.db")
with open("cost_sheet.json") as f:
    cost = json.load(f)

GM_RATE = cost["gross_margin_on_goods"]
PKG_COST = cost["packaging_cost_per_order"]
NIGHT_STORE_COST = cost["night_store_cost_per_store_per_night_inr"]

# Check date range since launch
date_range = pd.read_sql_query("""
SELECT MIN(date_ist) AS min_date, MAX(date_ist) AS max_date,
       COUNT(DISTINCT date_ist) AS total_days
FROM orders_delivered
WHERE since_launch = 1
""", conn)
print("=== DATE RANGE SINCE LAUNCH ===")
print(date_range.to_string(index=False))

n_nights = int(date_range["total_days"].iloc[0])
n_night_stores = pd.read_sql_query("SELECT COUNT(*) AS n FROM stores WHERE night_enabled = 1", conn)["n"].iloc[0]
total_night_store_cost = n_nights * n_night_stores * NIGHT_STORE_COST
print(f"Nights since launch: {n_nights}, Night-enabled stores: {n_night_stores}, Total night store cost: INR {total_night_store_cost:,.2f}")

queries = {
    "Q1_delivered_orders_all_16_weeks": """
        SELECT COUNT(*) AS delivered_orders
        FROM orders_delivered;
    """,
    "Q2_net_gmv_by_city_since_launch": """
        SELECT city,
               ROUND(SUM(gmv), 2) AS gross_gmv,
               ROUND(SUM(refund_gmv), 2) AS refunds,
               ROUND(SUM(net_gmv), 2) AS net_gmv
        FROM orders_delivered
        WHERE since_launch = 1
        GROUP BY city
        ORDER BY net_gmv DESC;
    """,
    "Q3_night_order_share_since_launch": """
        SELECT COUNT(*) AS total_orders,
               SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS night_orders,
               ROUND(100.0 * SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
        FROM orders_delivered
        WHERE since_launch = 1;
    """,
    "Q4_aov_night_vs_day_since_launch": """
        SELECT CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
               COUNT(*) AS orders,
               ROUND(AVG(gmv), 2) AS aov_gmv
        FROM orders_delivered
        WHERE since_launch = 1
        GROUP BY is_night;
    """,
    "Q5_ontime_pct_night_vs_day_since_launch": """
        SELECT CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
               COUNT(*) AS orders,
               SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS ontime_orders,
               ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 2) AS ontime_pct
        FROM orders_delivered
        WHERE since_launch = 1
        GROUP BY is_night;
    """,
    "Q6_contribution_margin_night_vs_day_since_launch": f"""
        WITH order_econ AS (
            SELECT o.order_id,
                   o.is_night,
                   (0.22 * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
                   c.rider_cost_per_order AS rider_cost,
                   {PKG_COST} AS pkg_cost
            FROM orders_delivered o
            JOIN cost_rider_by_hour c ON o.hour_ist = c.hour
            WHERE o.since_launch = 1
        )
        SELECT CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
               COUNT(*) AS orders,
               ROUND(AVG(net_revenue), 2) AS avg_net_rev,
               ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
               ROUND(AVG(pkg_cost), 2) AS avg_pkg_cost,
               ROUND(CASE WHEN is_night = 1 THEN {total_night_store_cost} / COUNT(*) ELSE 0.0 END, 2) AS avg_night_store_cost,
               ROUND(AVG(net_revenue - rider_cost - pkg_cost) - CASE WHEN is_night = 1 THEN {total_night_store_cost} / COUNT(*) ELSE 0.0 END, 2) AS cm_per_order
        FROM order_econ
        GROUP BY is_night;
    """,
    "Q7_city_most_negative_cm_per_night_order": f"""
        WITH night_stores_per_city AS (
            SELECT city, COUNT(*) AS n_stores
            FROM stores
            WHERE night_enabled = 1
            GROUP BY city
        ),
        city_night_econ AS (
            SELECT o.city,
                   COUNT(*) AS night_orders,
                   SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee) AS total_net_rev,
                   SUM(c.rider_cost_per_order) AS total_rider_cost,
                   SUM({PKG_COST}) AS total_pkg_cost
            FROM orders_delivered o
            JOIN cost_rider_by_hour c ON o.hour_ist = c.hour
            WHERE o.since_launch = 1 AND o.is_night = 1
            GROUP BY o.city
        )
        SELECT e.city,
               e.night_orders,
               ROUND((e.total_net_rev - e.total_rider_cost - e.total_pkg_cost - (ns.n_stores * {n_nights} * {NIGHT_STORE_COST})) / e.night_orders, 2) AS cm_per_night_order
        FROM city_night_econ e
        JOIN night_stores_per_city ns ON e.city = ns.city
        ORDER BY cm_per_night_order ASC;
    """,
    "Q8_night_repeat_rate_since_launch": """
        WITH cust_night AS (
            SELECT customer_id, COUNT(*) AS night_orders
            FROM orders_delivered
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY customer_id
        )
        SELECT COUNT(*) AS night_customers,
               SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
               ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct
        FROM cust_night;
    """,
    "Q9_refund_rate_night_vs_day_since_launch": """
        SELECT CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS period,
               ROUND(SUM(gmv), 2) AS gross_gmv,
               ROUND(ABS(SUM(refund_gmv)), 2) AS refunded_gmv,
               ROUND(100.0 * ABS(SUM(refund_gmv)) / SUM(gmv), 2) AS refund_rate_pct
        FROM orders_delivered
        WHERE since_launch = 1
        GROUP BY is_night;
    """,
    "Q12_experiment_night_orders_per_user_since_launch": """
        WITH night_orders_by_user AS (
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
        LEFT JOIN night_orders_by_user n ON e.customer_id = n.customer_id
        GROUP BY e.experiment_group;
    """
}

for name, q in queries.items():
    print(f"\n=== {name} ===")
    df = pd.read_sql_query(q, conn)
    print(df.to_string(index=False))

# Compute % lift for Q12
q12_df = pd.read_sql_query(queries["Q12_experiment_night_orders_per_user_since_launch"], conn)
fd_rate = q12_df.loc[q12_df["experiment_group"] == "free_delivery", "night_orders_per_user"].iloc[0]
ctrl_rate = q12_df.loc[q12_df["experiment_group"] == "control", "night_orders_per_user"].iloc[0]
lift_pct = (fd_rate - ctrl_rate) / ctrl_rate * 100
print(f"\nQ12 % Lift (free_delivery vs control): {lift_pct:.2f}%")

# Unit Economics by Hour Band (M2)
ue_hour = pd.read_sql_query(f"""
    SELECT CASE
               WHEN hour_ist BETWEEN 0 AND 3 THEN '00:00-04:00 (Night)'
               WHEN hour_ist IN (4, 5, 22, 23) THEN '22:00-06:00 (Shoulder)'
               ELSE '06:00-22:00 (Day)'
           END AS hour_band,
           COUNT(*) AS orders,
           ROUND(AVG(gmv), 2) AS avg_gmv,
           ROUND(AVG(discount), 2) AS avg_discount,
           ROUND(AVG(delivery_fee), 2) AS avg_deliv_fee,
           ROUND(AVG(0.22 * (gmv - discount) + delivery_fee), 2) AS avg_net_rev,
           ROUND(AVG(c.rider_cost_per_order), 2) AS avg_rider_cost,
           {PKG_COST} AS avg_pkg_cost,
           ROUND(AVG(0.22 * (gmv - discount) + delivery_fee - c.rider_cost_per_order - {PKG_COST}), 2) AS cm_before_store
    FROM orders_delivered o
    JOIN cost_rider_by_hour c ON o.hour_ist = c.hour
    WHERE o.since_launch = 1
    GROUP BY hour_band
    ORDER BY orders DESC;
""", conn)
print("\n=== M2: UNIT ECONOMICS BY HOUR BAND (SINCE LAUNCH) ===")
print(ue_hour.to_string(index=False))

conn.close()
