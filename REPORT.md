# Zippto Night Owl: Data Quality, Unit Economics, Experiment Readout & CFO Memo

## M6. CFO Memo (1 Page)

**To:** Chief Financial Officer, Zippto  
**From:** Data Analytics  
**Date:** 22 December 2026  
**Subject:** Night Owl (00:00–04:00 IST) & Free-Delivery Experiment — **Recommendation: Do Not Scale Free Delivery; Restructure Night Operations**

### Decision
1. **Kill the Free-Delivery Promo for Night Orders:** Do not roll out free delivery to all users. It destroys unit economics without creating durable demand.
2. **Restructure Night Store Footprint:** Night delivery is currently **margin-negative (-₹21.52/order)** after fixed store costs (₹2,060,800 across 16 stores × 56 nights). Consolidate night operations to high-density hubs (Bengaluru, Mumbai) and pause or time-gate low-density cities (**Hyderabad at -₹52.14/order** and **Gurugram at -₹50.65/order**).

### Three Pieces of Evidence
1. **Night Orders Are Margin-Negative (-₹21.52/order vs. +₹97.17/order Day):** While night orders generate +₹48.71/order before fixed store costs, the ₹2,300/store/night fixed cost adds **₹70.23/order** across 29,343 night orders, pulling contribution margin to **-₹21.52/order**. Night AOV is also 17.4% lower than day (₹475.08 vs. ₹575.30), and refund rates are higher (2.72% vs. 1.81%).
2. **Free Delivery Lift Decayed Completely to Zero (Novelty Effect):** Although `free_delivery` showed a +14.85% overall lift in night orders/user (0.7467 vs. 0.6501, $p = 1.66 \times 10^{-10}$), weekly tracking reveals a classic novelty decay: **+36.6%** in Week 9, **+12.0%** in Week 11, **+7.5%** in Week 15, and **-0.03%** in Week 16. Meanwhile, it did not improve conversion (+1.67%, $p = 0.377$) or AOV (+0.21%, $p = 0.707$), and it slashed night CM (before store cost) by **-39.9%** (₹37.26 vs. ₹61.99).
3. **No Cross-Day Halo Effect:** Night-active users do **not** order more during the day (3.4391 vs. 3.4373 day orders/user, $p = 0.960$), meaning night losses cannot be subsidized by increased daytime LTV.

### Key Risks
- **Customer Churn in Night Cohort:** Removing free delivery may cause a short-term dip in night repeat rate (currently 85.72%), though Week 16 parity suggests organic demand has already stabilized.
- **Fixed Cost Stranding:** Closing night shifts in Hyderabad and Gurugram saves ₹18,400/night (8 stores × ₹2,300), but requires rider shift reallocation.

---

## M1. Data Quality Audit

| Issue | Raw Rows Affected | Fix Applied | Before → After |
| :--- | :--- | :--- | :--- |
| **Mixed UTC & IST Timestamps** | 102,224 (`legacy_pos`, `Z` suffix) | Parsed `legacy_pos` as UTC, converted to `Asia/Kolkata` (+05:30 IST); `app` (238,025) parsed as IST. | 102,224 UTC → 0 UTC |
| **Non-Canonical City Spellings** | 102,359 | Stripped whitespace and mapped variants (`BLR`, `Bangalore`, `bengaluru`, `Bombay`, `mumbai`, `Gurgaon`, `gurugram`, `Hyd`, `hyderabad`) to 4 canonical cities. | 13+ variants → 4 cities |
| **Test Orders (`is_test=True`)** | 917 | Filtered out `is_test == True`. | 340,249 → 339,332 |
| **Duplicate `(order_id, status)` Rows** | 3,685 (non-test) / 3,702 (all raw) | Deduplicated on `(order_id, status)` *after* standardizing city and IST timestamp (catching cross-system `app`/`legacy_pos` duplicates). | 339,332 → 335,647 |
| **Refunds as Separate Negative Rows** | 10,005 (`REFUNDED`, `-R` suffix) | Stripped `-R` suffix from `order_id` to link refunded GMV back to `DELIVERED` orders. | 0 matched → 10,005 matched |
| **Non-Delivered Orders** | 8,661 (`CANCELLED`) + 10,005 (`REFUNDED`) | Filtered to `status == 'DELIVERED'` for order-level metrics. | 335,647 → **316,981 delivered** |

---

## M2. Unit Economics (Since Launch: 28 Sep – 22 Nov 2026, 56 Days)

| Hour Band | Orders | Avg GMV | Avg Discount | Avg Deliv Fee | Avg Net Rev | Avg Rider Cost | Avg Pkg Cost | CM Before Store | Night Store Cost/Order | **Final CM/Order** |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **06:00–22:00 (Day)** | 129,727 | ₹575.28 | ₹11.73 | ₹15.00 | ₹138.98 | ₹34.00 | ₹7.00 | ₹97.98 | ₹0.00 | **+₹97.98** |
| **22:00–06:00 (Shoulder)** | 14,656 | ₹575.48 | ₹11.74 | ₹15.00 | ₹139.02 | ₹42.00 | ₹7.00 | ₹90.02 | ₹0.00 | **+₹90.02** |
| **00:00–04:00 (Night)** | 29,343 | ₹475.08 | ₹10.84 | ₹11.58 | ₹113.71 | ₹58.00 | ₹7.00 | ₹48.71 | ₹70.23 | **-₹21.52** |

---

## M3. The 12 Business Questions (Answer Table)

| # | Question | Answer | SQL Query (against `zippto.db`) |
| :--- | :--- | :--- | :--- |
| **1** | Delivered orders after cleaning (all 16 weeks) | **316,981** | `SELECT COUNT(*) FROM orders_delivered;` |
| **2** | Net GMV by city since launch (ranked) | 1. **Bengaluru**: ₹32,123,771.74<br>2. **Mumbai**: ₹29,164,027.49<br>3. **Gurugram**: ₹17,017,372.66<br>4. **Hyderabad**: ₹16,815,852.52 | `SELECT city, ROUND(SUM(net_gmv), 2) AS net_gmv FROM orders_delivered WHERE since_launch = 1 GROUP BY city ORDER BY net_gmv DESC;` |
| **3** | Share of orders since launch that are night orders (%) | **16.89%** (29,343 / 173,726) | `SELECT ROUND(100.0 * SUM(is_night) / COUNT(*), 2) FROM orders_delivered WHERE since_launch = 1;` |
| **4** | AOV (GMV) of night and day orders since launch | **Night**: ₹475.08 \| **Day**: ₹575.30 | `SELECT is_night, ROUND(AVG(gmv), 2) FROM orders_delivered WHERE since_launch = 1 GROUP BY is_night;` |
| **5** | On-time % for night and day orders since launch | **Night**: 80.31% \| **Day**: 66.58% | `SELECT is_night, ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 2) FROM orders_delivered WHERE since_launch = 1 GROUP BY is_night;` |
| **6** | Contribution margin per order (night vs day, since launch) | **Night**: -₹21.52 \| **Day**: +₹97.17 | See `02_questions_and_unit_economics.py` (includes ₹2,060,800 night store cost). |
| **7** | City with most negative CM per night order | **Hyderabad** (-₹52.14/order) | See `02_questions_and_unit_economics.py` (`ORDER BY cm_per_night_order ASC`). |
| **8** | Night repeat rate since launch (2+ night orders) | **85.72%** (7,687 / 8,968) | `WITH c AS (SELECT customer_id, COUNT(*) n FROM orders_delivered WHERE since_launch=1 AND is_night=1 GROUP BY 1) SELECT ROUND(100.0*SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END)/COUNT(*), 2) FROM c;` |
| **9** | Refund rate (refunded GMV as % of GMV) since launch | **Night**: 2.72% \| **Day**: 1.81% | `SELECT is_night, ROUND(100.0 * ABS(SUM(refund_gmv)) / SUM(gmv), 2) FROM orders_delivered WHERE since_launch = 1 GROUP BY is_night;` |
| **10** | Duplicate order rows removed | **3,685** (non-test) / **3,702** (all raw) | `orders_no_test.drop_duplicates(subset=['order_id', 'status'])` |
| **11** | Raw rows with timestamps in UTC | **102,224** | `orders['created_at'].str.endswith('Z').sum()` |
| **12** | Experiment: night orders/user & % lift since launch | **Free Delivery**: 0.7467 \| **Control**: 0.6501 \| **Lift**: **+14.86%** | See `02_questions_and_unit_economics.py` (`Q12`). |

---

## M4. Experiment Readout (Free Delivery vs. Control)

- **Randomisation Check:** Balanced group sizes (21,098 `free_delivery` vs. 20,902 `control`), balanced across cities ($\chi^2 = 2.41, p = 0.4925$), and balanced pre-launch order frequency (3.4076 vs. 3.4141 orders/user, $p = 0.8257$).
- **Primary Metrics (Since Launch):**
  - **Night Conversion Rate:** 21.53% vs. 21.18% (+0.35 pp, 95% CI [-0.43 pp, +1.14 pp], $p = 0.377$) — **Not significant**.
  - **Night Orders / Assigned User:** 0.7467 vs. 0.6501 (+0.0966, 95% CI [+0.0670, +0.1262], **+14.85% lift**, $p = 1.66 \times 10^{-10}$).
  - **Night AOV:** ₹475.54 vs. ₹474.54 (+₹0.99, 95% CI [-₹4.19, +₹6.18], $p = 0.707$) — **Not significant**.
  - **Night CM (Before Store Cost) / Order:** ₹37.26 vs. ₹61.99 (-₹24.73, 95% CI [-₹25.86, -₹23.59], **-39.89%**, $p < 10^{-16}$).
- **Novelty Effect:** Weekly lift decayed monotonically from **+36.57%** (Week 9) → **+27.19%** (Week 10) → **+12.05%** (Week 11) → **+7.47%** (Week 15) → **-0.03%** (Week 16).

---

## M7. AI Judgment

- **Where AI Helped:** Rapidly scaffolding the cleaning pipeline, SQLite schema, statistical tests (t-tests, $\chi^2$, CIs), and the interactive Streamlit dashboard.
- **How We Checked It:** Verified every intermediate count against raw CSVs, asserted zero unmapped city strings, and cross-checked SQLite query outputs against pandas aggregations.
- **One Place It Was Wrong:** Initially, joining `orders_refunded` to `orders_delivered` on `order_id` yielded **0 matches** (0.0% refund rate) because refunded rows had `-R` appended to `order_id` (e.g., `O0306630-R`). Inspecting the raw `order_id` values caught the bug immediately, and stripping `-R` fixed Q2 and Q9.

---

## Bonus Analyses

1. **Do Night Users Order More During the Day?** No. Night-active users placed **3.4391** day orders/user vs. **3.4373** for non-night users ($p = 0.960$).
2. **4-Week Night Demand Forecast (Weeks 17–20):** Linear trend on Weeks 9–16 (`[3946, 3766, 3791, 3560, 3538, 3637, 3567, 3538]`, slope = -51.61 orders/week, $R^2 = 0.705$) projects **3,436** (W17), **3,384** (W18), **3,332** (W19), and **3,281** (W20) night orders.
3. **Store-Level Night Profitability (SQL):** Out of 16 night-enabled stores, **only 1 store (`SBEN01`, Bengaluru)** is net-profitable (+₹636.62 over 56 nights). All 8 stores in Hyderabad and Gurugram lose between -₹62,992 and -₹67,813 each.

| Store ID | City | Night Orders | CM Before Store (₹) | Store Fixed Cost (₹) | Net Night Profit (₹) |
| :--- | :--- | ---: | ---: | ---: | ---: |
| `SBEN01` | Bengaluru | 2,588 | 129,436.62 | 128,800.00 | **+636.62** |
| `SBEN03` | Bengaluru | 2,471 | 123,155.88 | 128,800.00 | -5,644.12 |
| `SBEN00` | Bengaluru | 2,517 | 122,847.38 | 128,800.00 | -5,952.62 |
| `SBEN02` | Bengaluru | 2,494 | 121,944.40 | 128,800.00 | -6,855.60 |
| `SMUM02` | Mumbai | 2,311 | 114,261.75 | 128,800.00 | -14,538.25 |
| `SHYD00` | Hyderabad | 1,260 | 60,986.51 | 128,800.00 | **-67,813.49** |

4. **Promo Code ROI (`NIGHT15` vs `NO_PROMO`, SQL):** `NIGHT15` (5,317 night orders) averages ₹59.82 discount and ₹37.41 CM (before store cost) vs. ₹51.21 for `NO_PROMO` (24,026 orders), with no AOV lift (₹472.33 vs. ₹475.68).

| Promo Code | Night Orders | Avg GMV (₹) | Avg Discount (₹) | Avg CM Before Store (₹) |
| :--- | ---: | ---: | ---: | ---: |
| `NO_PROMO` | 24,026 | 475.68 | 0.00 | **51.21** |
| `NIGHT15` | 5,317 | 472.33 | 59.82 | **37.41** |

5. **Hourly Night Demand Decay (SQL):** 41.9% of night orders occur in Hour 0 (`00:00–01:00`: 12,281 orders), tapering to 10.1% in Hour 3 (`03:00–04:00`: 2,963 orders), while SLA remains ~80% on-time across all 4 hours.

| Hour (IST) | Night Orders | Avg Delivery (mins) | On-Time % | Avg CM Before Store (₹) |
| :---: | ---: | ---: | ---: | ---: |
| `0` (00:00–01:00) | 12,281 | 12.48 | 80.93% | 48.85 |
| `1` (01:00–02:00) | 8,796 | 12.54 | 80.12% | 48.20 |
| `2` (02:00–03:00) | 5,303 | 12.59 | 79.37% | 48.93 |
| `3` (03:00–04:00) | 2,963 | 12.46 | 80.02% | 49.24 |

6. **Weekend vs. Weekday Night Demand (SQL):** Flat across the week—**524.4 orders/night** on Fri–Sun (12,585 orders / 24 nights) vs. **523.7 orders/night** on Mon–Thu (16,758 orders / 32 nights). Therefore, **city consolidation & cutting Hour 3 (03:00–04:00)** is a better lever than weekend-only staffing.
7. **On-Time vs. Late Night Refund Rate (SQL):** **2.74%** on Late night orders vs. **2.71%** on On-Time night orders—proving the elevated night refund rate (2.72% vs. 1.81% Day) is driven by **night picking/catalog quality**, not delivery delays.
8. **Customer Tenure (SQL):** **100% of night orders (29,343 / 29,343)** were placed by **existing pre-launch customers** (8,968 users), confirming Night Owl is a retention/frequency play rather than a new-user acquisition channel.
