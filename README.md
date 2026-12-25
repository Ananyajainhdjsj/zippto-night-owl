# Zippto Night Owl Analytics (v1.1)

End-to-end data cleaning, unit economics, A/B experiment readout, SQL analytics, Power BI model, and interactive Streamlit dashboard for **Zippto Night Owl** (00:00–04:00 IST delivery).

## ✨ Project USP & Differentiators
- **Live Natural-Language-to-SQL Generator:** The Streamlit app doesn't just show static charts—it includes an **"Ask the Data"** tab that displays exact SQL queries and live outputs for all 12 business questions *and* dynamically generates and executes SQLite queries for custom user questions.
- **Cross-System Deduplication Catch:** Identified that `app` (IST) and `legacy_pos` (UTC) logged 2,569+ duplicate orders with different city casing and timezone formats—catching **3,685** non-test duplicates instead of only 1,133 exact row matches.
- **Refund Linkage (`-R` Suffix):** Caught that `REFUNDED` rows append `-R` to `order_id` (`O0306630-R`), enabling accurate net GMV and refund rate calculations.
- **Novelty Effect & Store-Level Granularity:** Proved that `free_delivery` lift decayed from **+36.6% (Week 9)** to **-0.03% (Week 16)**, and pinpointed that **only 1 of 16 night stores (`SBEN01`)** is net-profitable.

## 📁 Project Structure

```text
├── input/                          # Raw dataset & cost sheets
│   ├── orders.csv                  # ~340k raw order rows (16 weeks)
│   ├── customers.csv               # Customer dimension
│   ├── stores.csv                  # Store dimension (night_enabled flag)
│   ├── riders.csv                  # Rider dimension
│   ├── experiment_assignment.csv   # free_delivery vs control
│   ├── cost_rider_by_hour.csv      # Hourly rider cost per order
│   ├── cost_sheet.json             # Margin, packaging, night store cost
│   └── questions.md                # The 12 business questions
├── output/                         # Cleaned data & SQLite database
│   ├── orders_delivered_clean.csv  # 316,981 cleaned delivered orders
│   ├── orders_refunded_clean.csv   # 10,005 cleaned refunded rows
│   └── zippto.db                   # SQLite DB for SQL & Streamlit
├── powerbi/                        # Power BI setup & DAX measures
│   ├── DAX_Measures.md             # All KPI, margin & experiment DAX
│   └── PowerBI_Setup_Guide.md      # Star-schema & report page guide
├── 01_clean_and_audit.py           # Data quality audit & cleaning pipeline
├── 02_questions_and_unit_economics.py # 12 business questions & unit economics
├── 03_experiment_and_bonus.py      # A/B experiment, novelty & bonus analyses
├── 04_bonus_sql_deep_dive.py       # Store profitability, promo ROI, hourly SLA
├── app.py                          # Streamlit dashboard + SQL generator
├── requirements.txt                # Python dependencies for deployment
└── REPORT.md                       # Consolidated report & 1-page CFO memo
```

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Launch the Streamlit Dashboard
```bash
streamlit run app.py
```
Features:
- **Unit Economics & Drill-Down:** Filter by city, hour band, week, and experiment group.
- **Experiment Readout:** Weekly `free_delivery` vs `control` tracking (novelty decay).
- **Ask the Data (SQL Generator):** Run the 12 pre-fed business questions or type custom questions to dynamically generate and execute SQL against `output/zippto.db`.

## 📊 Key Findings (Summary)
- **Data Quality:** Fixed 102,224 UTC (`legacy_pos`) timestamps to IST, normalized 102,359 city spellings, removed 917 test orders, deduplicated 3,685 `(order_id, status)` rows, and linked 10,005 `-R` refunded rows → **316,981 delivered orders**.
- **Unit Economics:** Night orders are **-₹21.52/order** (vs. **+₹97.17/order** Day) due to ₹2,300/store/night fixed costs. **Hyderabad** is most negative (**-₹52.14/order**); only 1 of 16 night stores (`SBEN01`) is net-profitable.
- **Experiment:** `free_delivery` lifted night orders/user by **+14.85%** overall, but decayed from **+36.57%** (Week 9) to **-0.03%** (Week 16) while cutting night CM/order by **-39.89%**.
- **Bonus Deep-Dives (SQL-Verified):**
  - **Weekend vs. Weekday:** Flat demand (**524.4** Fri–Sun vs. **523.7** Mon–Thu orders/night) → cut Hour 3 (`03:00–04:00`) or consolidate cities rather than weekend-only staffing.
  - **Refund Root Cause:** Late night orders have **2.74%** refund rate vs. **2.71%** On-Time → refunds are driven by night picking/catalog quality, not SLA delays.
  - **Customer Tenure:** **100%** of night orders (29,343) came from existing pre-launch customers.
- **CFO Recommendation:** Do not scale free delivery; consolidate night operations to high-density Bengaluru/Mumbai hubs.

See [REPORT.md](REPORT.md) for the full CFO memo, 12-question answer table, and bonus analyses.
