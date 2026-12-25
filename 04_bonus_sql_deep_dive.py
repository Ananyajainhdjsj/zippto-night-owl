import sqlite3
import pandas as pd

conn = sqlite3.connect("zippto.db")

queries = {
    "Bonus_3_Store_Level_Night_Profitability": """
        SELECT s.store_id, s.city,
               COUNT(o.order_id) AS night_orders,
               ROUND(SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee - c.rider_cost_per_order - 7.0), 2) AS cm_before_store,
               ROUND(56 * 2300.0, 2) AS store_fixed_cost,
               ROUND(SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee - c.rider_cost_per_order - 7.0) - (56 * 2300.0), 2) AS net_night_profit
        FROM stores s
        LEFT JOIN orders_delivered o ON s.store_id = o.store_id AND o.since_launch = 1 AND o.is_night = 1
        LEFT JOIN cost_rider_by_hour c ON o.hour_ist = c.hour
        WHERE s.night_enabled = 1
        GROUP BY s.store_id, s.city
        ORDER BY net_night_profit DESC;
    """,
    "Bonus_4_Promo_Code_ROI_Since_Launch": """
        SELECT COALESCE(promo_code, 'NO_PROMO') AS promo_code,
               COUNT(*) AS orders,
               ROUND(AVG(gmv), 2) AS avg_gmv,
               ROUND(AVG(discount), 2) AS avg_discount,
               ROUND(AVG(0.22 * (gmv - discount) + delivery_fee - c.rider_cost_per_order - 7.0), 2) AS avg_cm_before_store
        FROM orders_delivered o
        JOIN cost_rider_by_hour c ON o.hour_ist = c.hour
        WHERE o.since_launch = 1 AND o.is_night = 1
        GROUP BY COALESCE(promo_code, 'NO_PROMO')
        ORDER BY orders DESC;
    """,
    "Bonus_5_Hourly_SLA_and_CM_Night_Window": """
        SELECT o.hour_ist,
               COUNT(*) AS orders,
               ROUND(AVG(o.delivered_minutes), 2) AS avg_delivery_mins,
               ROUND(100.0 * SUM(CASE WHEN o.delivered_minutes <= o.promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 2) AS ontime_pct,
               ROUND(AVG(0.22 * (o.gmv - o.discount) + o.delivery_fee - c.rider_cost_per_order - 7.0), 2) AS avg_cm_before_store
        FROM orders_delivered o
        JOIN cost_rider_by_hour c ON o.hour_ist = c.hour
        WHERE o.since_launch = 1 AND o.is_night = 1
        GROUP BY o.hour_ist
        ORDER BY o.hour_ist;
    """
}

for name, q in queries.items():
    print(f"\n=== {name} ===")
    df = pd.read_sql_query(q, conn)
    print(df.to_string(index=False))

conn.close()
