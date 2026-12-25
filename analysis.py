import pandas as pd
import numpy as np
import json

# 1. Load the files
orders = pd.read_csv("orders.csv")
stores = pd.read_csv("stores.csv")
exp = pd.read_csv("experiment_assignment.csv")
rider_cost = pd.read_csv("cost_rider_by_hour.csv")
with open("cost_sheet.json") as f:
    cost_sheet = json.load(f)

# Q11: Raw rows with UTC timestamps
utc_mask = orders["created_at"].str.contains("Z|\\+", regex=True, na=False)
print("Q11 - Raw UTC rows:", int(utc_mask.sum()))

# Convert all timestamps to IST
ts_utc = pd.to_datetime(orders.loc[utc_mask, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
ts_ist = pd.to_datetime(orders.loc[~utc_mask, "created_at"])
orders["created_at_ist"] = pd.NaT
orders.loc[utc_mask, "created_at_ist"] = ts_utc
orders.loc[~utc_mask, "created_at_ist"] = ts_ist

# Fix city spellings
city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
orders["city_clean"] = orders["city"].astype(str).str.strip().str.lower().map(city_map)

# Q10: Remove exact duplicate rows
raw_count = len(orders)
orders_clean = orders.drop_duplicates().copy()
print("Q10 - Duplicate rows removed:", raw_count - len(orders_clean))

# Remove test orders
orders_clean = orders_clean[orders_clean["is_test"] == False].copy()

# Add Night/Day and Since Launch flags
orders_clean["hour_ist"] = orders_clean["created_at_ist"].dt.hour
orders_clean["is_night"] = (orders_clean["hour_ist"] >= 0) & (orders_clean["hour_ist"] < 4)
orders_clean["since_launch"] = orders_clean["created_at_ist"] >= pd.Timestamp("2026-09-28 00:00:00")

# Delivered & Refund tables
delivered_all = orders_clean[orders_clean["status"] == "DELIVERED"].copy()
delivered_launch = delivered_all[delivered_all["since_launch"]].copy()
refunds_launch = orders_clean[(orders_clean["status"] == "REFUNDED") & (orders_clean["since_launch"])].copy()

# Q1: Delivered orders (all 16 weeks)
print("Q1 - Delivered orders (all 16 weeks):", len(delivered_all))

# Q2: Net GMV by city since launch
net_gmv = delivered_launch.groupby("city_clean")["gmv"].sum().add(
    refunds_launch.groupby("city_clean")["gmv"].sum(), fill_value=0
).sort_values(ascending=False)
print("\nQ2 - Net GMV by city (ranked):\n", net_gmv.round(2))

# Q3: Night order share (%)
print(f"\nQ3 - Night order share: {delivered_launch['is_night'].mean() * 100:.2f}%")

# Q4: AOV (GMV)
print("\nQ4 - AOV (False=Day, True=Night):\n", delivered_launch.groupby("is_night")["gmv"].mean().round(2))

# Q5: On-time %
delivered_launch["on_time"] = delivered_launch["delivered_minutes"] <= delivered_launch["promised_minutes"]
print("\nQ5 - On-time % (False=Day, True=Night):\n", (delivered_launch.groupby("is_night")["on_time"].mean() * 100).round(2))

# Q6 & Q7: Contribution Margin per order
gm = cost_sheet["gross_margin_on_goods"]
pkg = cost_sheet["packaging_cost_per_order"]
store_night_cost = cost_sheet["night_store_cost_per_store_per_night_inr"]
rider_map = rider_cost.set_index("hour")["rider_cost_per_order"].to_dict()

delivered_launch["rider_cost"] = delivered_launch["hour_ist"].map(rider_map)
delivered_launch["net_revenue"] = gm * (delivered_launch["gmv"] - delivered_launch["discount"]) + delivered_launch["delivery_fee"]
delivered_launch["date_ist"] = delivered_launch["created_at_ist"].dt.date

night_stores = stores[stores["night_enabled"] == True]["store_id"].tolist()
night_dates = sorted(delivered_launch[delivered_launch["is_night"]]["date_ist"].unique())
store_nights = pd.MultiIndex.from_product([night_stores, night_dates], names=["store_id", "date_ist"]).to_frame(index=False)
store_nights = store_nights.merge(stores[["store_id", "city"]], on="store_id", how="left")

night_deliv = delivered_launch[delivered_launch["is_night"]].copy()
day_deliv = delivered_launch[~delivered_launch["is_night"]].copy()

total_night_cm = (night_deliv["net_revenue"] - night_deliv["rider_cost"] - pkg).sum() - (len(store_nights) * store_night_cost)
night_cm_per_order = total_night_cm / len(night_deliv)
day_cm_per_order = (day_deliv["net_revenue"] - day_deliv["rider_cost"] - pkg).mean()
print(f"\nQ6 - Contribution Margin/order: Night={night_cm_per_order:.2f}, Day={day_cm_per_order:.2f}")

city_night_cm = night_deliv.groupby("city_clean").apply(
    lambda g: ((g["net_revenue"] - g["rider_cost"] - pkg).sum() - (store_nights["city"] == g.name).sum() * store_night_cost) / len(g)
).sort_values()
print("\nQ7 - Night CM/order by city:\n", city_night_cm.round(2))

# Q8: Night repeat rate
night_cust = night_deliv.groupby("customer_id")["order_id"].nunique()
print(f"\nQ8 - Night repeat rate: {(night_cust >= 2).mean() * 100:.2f}%")

# Q9: Refund rate by refund row IST timestamp
ref_gmv = refunds_launch.groupby("is_night")["gmv"].sum().abs()
del_gmv = delivered_launch.groupby("is_night")["gmv"].sum()
print("\nQ9 - Refund rate % (False=Day, True=Night):\n", (ref_gmv / del_gmv * 100).round(2))

# Q12: Experiment readout
exp_launch = night_deliv.merge(exp, on="customer_id", how="inner")
rates = exp_launch.groupby("experiment_group")["order_id"].nunique() / exp.groupby("experiment_group")["customer_id"].nunique()
lift = (rates["free_delivery"] - rates["control"]) / rates["control"] * 100
print("\nQ12 - Night orders/assigned user:\n", rates.round(5))
print(f"Q12 - Lift: {lift:.2f}%")
