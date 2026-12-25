import json
import sqlite3
import numpy as np
import pandas as pd
from scipy import stats

conn = sqlite3.connect("zippto.db")
with open("cost_sheet.json") as f:
    cost = json.load(f)

PKG_COST = cost["packaging_cost_per_order"]

orders = pd.read_sql_query("""
    SELECT o.*, c.rider_cost_per_order
    FROM orders_delivered o
    JOIN cost_rider_by_hour c ON o.hour_ist = c.hour
""", conn)
exp = pd.read_sql_query("SELECT * FROM experiment_assignment", conn)
customers = pd.read_sql_query("SELECT * FROM customers", conn)
conn.close()

orders["net_revenue"] = 0.22 * (orders["gmv"] - orders["discount"]) + orders["delivery_fee"]
orders["cm_before_store"] = orders["net_revenue"] - orders["rider_cost_per_order"] - PKG_COST

# Merge experiment group onto customers
users = exp.merge(customers[["customer_id", "city"]], on="customer_id", how="left")

# 1. RANDOMISATION CHECK
print("=== M4: RANDOMISATION CHECK ===")
print("Group sizes:")
print(users["experiment_group"].value_counts())
ct_city = pd.crosstab(users["city"], users["experiment_group"])
chi2, p_city, _, _ = stats.chi2_contingency(ct_city)
print(f"\nCity balance chi2={chi2:.4f}, p={p_city:.4f}")
print(ct_city)

# Pre-launch (since_launch == 0) orders per user
pre_orders = orders[orders["since_launch"] == 0].groupby("customer_id").agg(
    pre_orders=("order_id", "count"),
    pre_gmv=("gmv", "sum")
).reset_index()
users_pre = users.merge(pre_orders, on="customer_id", how="left").fillna({"pre_orders": 0, "pre_gmv": 0.0})
fd_pre = users_pre[users_pre["experiment_group"] == "free_delivery"]
ct_pre = users_pre[users_pre["experiment_group"] == "control"]
t_pre, p_pre = stats.ttest_ind(fd_pre["pre_orders"], ct_pre["pre_orders"], equal_var=False)
print(f"\nPre-launch orders/user: free_delivery={fd_pre['pre_orders'].mean():.4f}, control={ct_pre['pre_orders'].mean():.4f}, p={p_pre:.4f}")

# 2. EXPERIMENT READOUT (SINCE LAUNCH, NIGHT ORDERS)
night_post = orders[(orders["since_launch"] == 1) & (orders["is_night"] == 1)].copy()
night_user_agg = night_post.groupby("customer_id").agg(
    night_orders=("order_id", "count"),
    night_gmv=("gmv", "sum"),
    night_cm_before_store=("cm_before_store", "sum")
).reset_index()

u = users.merge(night_user_agg, on="customer_id", how="left").fillna({
    "night_orders": 0, "night_gmv": 0.0, "night_cm_before_store": 0.0
})
u["converted"] = (u["night_orders"] > 0).astype(int)

fd = u[u["experiment_group"] == "free_delivery"]
ct = u[u["experiment_group"] == "control"]

def diff_ci(a, b, name):
    m1, m2 = a.mean(), b.mean()
    se = np.sqrt(a.var(ddof=1)/len(a) + b.var(ddof=1)/len(b))
    diff = m1 - m2
    ci_low, ci_high = diff - 1.96 * se, diff + 1.96 * se
    t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
    lift = (m1 - m2) / m2 * 100 if m2 != 0 else np.nan
    print(f"{name}: free_delivery={m1:.4f}, control={m2:.4f}, diff={diff:+.4f} (95% CI [{ci_low:+.4f}, {ci_high:+.4f}]), lift={lift:+.2f}%, p={p_val:.4e}")

print("\n=== M4: EXPERIMENT METRICS (USER-LEVEL, SINCE LAUNCH) ===")
diff_ci(fd["converted"], ct["converted"], "Night Conversion Rate")
diff_ci(fd["night_orders"], ct["night_orders"], "Night Orders per Assigned User")
diff_ci(fd["night_cm_before_store"], ct["night_cm_before_store"], "Night CM (before store) per User")

# Order-level AOV and CM (for night orders)
night_exp = night_post.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="inner")
fd_o = night_exp[night_exp["experiment_group"] == "free_delivery"]
ct_o = night_exp[night_exp["experiment_group"] == "control"]
print("\n=== M4: EXPERIMENT METRICS (ORDER-LEVEL, NIGHT ORDERS) ===")
diff_ci(fd_o["gmv"], ct_o["gmv"], "Night AOV (GMV)")
diff_ci(fd_o["cm_before_store"], ct_o["cm_before_store"], "Night CM (before store) per Order")

# 3. NOVELTY EFFECT OVER WEEKS (WEEKS 9-16)
print("\n=== M4: WEEKLY NOVELTY EFFECT (NIGHT ORDERS PER ASSIGNED USER) ===")
weekly = night_exp.groupby(["week_start", "experiment_group"]).agg(
    orders=("order_id", "count")
).reset_index()
n_fd = len(fd)
n_ct = len(ct)
weekly["orders_per_user"] = np.where(weekly["experiment_group"] == "free_delivery", weekly["orders"] / n_fd, weekly["orders"] / n_ct)
piv = weekly.pivot(index="week_start", columns="experiment_group", values="orders_per_user").reset_index()
piv["lift_pct"] = (piv["free_delivery"] - piv["control"]) / piv["control"] * 100
print(piv.to_string(index=False))

# 4. BONUS 1: DO NIGHT USERS ORDER MORE DURING THE DAY TOO?
print("\n=== BONUS 1: DAY ORDERING BEHAVIOR OF NIGHT USERS VS NON-NIGHT USERS (SINCE LAUNCH) ===")
post = orders[orders["since_launch"] == 1]
day_user = post[post["is_night"] == 0].groupby("customer_id").agg(
    day_orders=("order_id", "count"),
    day_gmv=("gmv", "sum")
).reset_index()
night_flag = post[post["is_night"] == 1][["customer_id"]].drop_duplicates()
night_flag["is_night_user"] = 1

bu = users[["customer_id"]].merge(night_flag, on="customer_id", how="left").fillna({"is_night_user": 0})
bu = bu.merge(day_user, on="customer_id", how="left").fillna({"day_orders": 0, "day_gmv": 0.0})
nu = bu[bu["is_night_user"] == 1]
nnu = bu[bu["is_night_user"] == 0]
diff_ci(nu["day_orders"], nnu["day_orders"], "Day Orders per User (Night Users vs Non-Night Users)")
diff_ci(nu["day_gmv"], nnu["day_gmv"], "Day GMV per User (Night Users vs Non-Night Users)")

# 5. BONUS 2: 4-WEEK NIGHT DEMAND FORECAST (WEEKS 17-20)
print("\n=== BONUS 2: 4-WEEK NIGHT DEMAND FORECAST ===")
wk_tot = night_post.groupby("week_start")["order_id"].count().reset_index().sort_values("week_start")
wk_tot["week_idx"] = np.arange(1, len(wk_tot) + 1)
slope, intercept, r_val, p_val, std_err = stats.linregress(wk_tot["week_idx"], wk_tot["order_id"])
print(f"Historical weekly night orders (Weeks 9-16): {wk_tot['order_id'].tolist()}")
print(f"Linear trend: slope={slope:.2f} orders/week, R^2={r_val**2:.4f}")
for w in range(9, 13):
    pred = intercept + slope * w
    print(f"Forecast Week {w+8} (post-launch week {w}): {pred:,.0f} night orders")
