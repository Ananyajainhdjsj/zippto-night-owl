import json
import sqlite3
import pandas as pd
import numpy as np

print("=== 1. LOADING RAW DATA ===")
orders = pd.read_csv("orders.csv", low_memory=False)
customers = pd.read_csv("customers.csv")
stores = pd.read_csv("stores.csv")
riders = pd.read_csv("riders.csv")
exp = pd.read_csv("experiment_assignment.csv")
cost_rider = pd.read_csv("cost_rider_by_hour.csv")
with open("cost_sheet.json") as f:
    cost_sheet = json.load(f)

raw_count = len(orders)
print(f"Raw orders rows: {raw_count:,}")

# Audit UTC timestamps
is_utc = orders["created_at"].astype(str).str.endswith("Z")
utc_count = int(is_utc.sum())
print(f"Raw rows with UTC timestamps (Z suffix / legacy_pos): {utc_count:,}")

# Audit test orders
test_count = int(orders["is_test"].sum())
print(f"Raw rows with is_test=True: {test_count:,}")

# Audit city spellings
city_map = {
    "Bengaluru": "Bengaluru",
    "bengaluru": "Bengaluru",
    "Bangalore": "Bengaluru",
    "BLR": "Bengaluru",
    "Mumbai": "Mumbai",
    "Bombay": "Mumbai",
    "mumbai": "Mumbai",
    "Gurugram": "Gurugram",
    "Gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "Hyderabad": "Hyderabad",
    "hyderabad": "Hyderabad",
    "Hyd": "Hyderabad",
}
orders["city_raw"] = orders["city"]
orders["city"] = orders["city"].astype(str).str.strip()
unmapped_cities = set(orders["city"].dropna().unique()) - set(city_map.keys())
assert not unmapped_cities, f"Unmapped cities: {unmapped_cities}"
non_canonical_city_count = int((orders["city_raw"] != orders["city"].map(city_map)).sum())
print(f"Raw rows with non-canonical city spelling: {non_canonical_city_count:,}")

# Step 1: Standardize city
orders["city"] = orders["city"].map(city_map)

# Step 2: Standardize timestamps to IST
ts_utc = pd.to_datetime(orders.loc[is_utc, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
ts_ist = pd.to_datetime(orders.loc[~is_utc, "created_at"])
orders["created_at_ist"] = pd.Series(index=orders.index, dtype="datetime64[ns]")
orders.loc[is_utc, "created_at_ist"] = ts_utc
orders.loc[~is_utc, "created_at_ist"] = ts_ist

# Step 3: Remove test orders
orders_no_test = orders[~orders["is_test"]].copy()
print(f"After removing is_test=True ({test_count:,} rows): {len(orders_no_test):,}")

# Step 4: Remove duplicate (order_id, status) rows
before_dedup = len(orders_no_test)
orders_dedup = orders_no_test.drop_duplicates(subset=["order_id", "status"], keep="first").copy()
dups_removed = before_dedup - len(orders_dedup)
print(f"Duplicate (order_id, status) rows removed (among non-test): {dups_removed:,}")
print(f"After deduplication: {len(orders_dedup):,}")

# Also check total duplicates if we deduplicated before removing test orders
total_dups_all = int(orders.duplicated(subset=["order_id", "status"]).sum())
print(f"(Note: total (order_id, status) duplicates in raw including test: {total_dups_all:,})")

# Step 5: Filter by status
status_counts = orders_dedup["status"].value_counts()
print("\nStatus counts after cleaning:")
print(status_counts)

delivered = orders_dedup[orders_dedup["status"] == "DELIVERED"].copy()
refunded = orders_dedup[orders_dedup["status"] == "REFUNDED"].copy()
cancelled = orders_dedup[orders_dedup["status"] == "CANCELLED"].copy()

print(f"\nDelivered orders after cleaning (all 16 weeks): {len(delivered):,}")
print(f"Refunded rows after cleaning: {len(refunded):,}")
print(f"Cancelled rows after cleaning: {len(cancelled):,}")

# Add time features to delivered
delivered["hour_ist"] = delivered["created_at_ist"].dt.hour
delivered["date_ist"] = delivered["created_at_ist"].dt.date.astype(str)
delivered["is_night"] = delivered["hour_ist"].isin([0, 1, 2, 3])
delivered["since_launch"] = delivered["created_at_ist"] >= pd.Timestamp("2026-09-28 00:00:00")
delivered["week_start"] = (delivered["created_at_ist"].dt.to_period("W-SUN").dt.start_time).dt.strftime("%Y-%m-%d")

# Merge refund info onto delivered orders (strip '-R' suffix from refunded order_id)
refunded["base_order_id"] = refunded["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
refund_agg = refunded.groupby("base_order_id", as_index=False)["gmv"].sum().rename(columns={"base_order_id": "order_id", "gmv": "refund_gmv"})
# Note: refund_gmv in refunded rows is negative; let's verify
print(f"Refund GMV min/max: {refund_agg['refund_gmv'].min()} to {refund_agg['refund_gmv'].max()}")
delivered = delivered.merge(refund_agg, on="order_id", how="left")
delivered["refund_gmv"] = delivered["refund_gmv"].fillna(0.0)
delivered["net_gmv"] = delivered["gmv"] + delivered["refund_gmv"]  # since refund_gmv is negative

# Save cleaned CSVs and SQLite DB
delivered.to_csv("orders_delivered_clean.csv", index=False)
refunded.to_csv("orders_refunded_clean.csv", index=False)

conn = sqlite3.connect("zippto.db")
delivered.to_sql("orders_delivered", conn, if_exists="replace", index=False)
refunded.to_sql("orders_refunded", conn, if_exists="replace", index=False)
customers.to_sql("customers", conn, if_exists="replace", index=False)
stores.to_sql("stores", conn, if_exists="replace", index=False)
riders.to_sql("riders", conn, if_exists="replace", index=False)
exp.to_sql("experiment_assignment", conn, if_exists="replace", index=False)
cost_rider.to_sql("cost_rider_by_hour", conn, if_exists="replace", index=False)
conn.close()
print("\nSaved orders_delivered_clean.csv, orders_refunded_clean.csv, and zippto.db!")
