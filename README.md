# Solar EPC Procurement Analytics & Automated Excel MIS

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite&logoColor=white)
![Excel Automation](https://img.shields.io/badge/Excel_MIS-openpyxl-217346?logo=microsoftexcel&logoColor=white)
![Solar EPC](https://img.shields.io/badge/Domain-Solar_EPC_Procurement-D97706)

An end-to-end **Solar EPC Procurement Data Analytics & Reporting Automation** project showcasing **ABC spend classification**, **weighted vendor scorecards**, **Purchase Price Variance (PPV)** tracking, **PO delay bottleneck analysis**, and **one-command Excel MIS workbook generation**.

> **Confidentiality & Data Transparency:** This project is inspired by real Solar EPC procurement analytics workflows (such as those encountered during solar sector internships) and uses **100% synthetic data** (`20` solar sites, `28` vendors, `3,400` POs) generated reproducibly via [`src/generate_data.py`](src/generate_data.py) (`SEED = 2027`). No real company or vendor data is used.

---

## Business Problem

In utility-scale and C&I Solar EPC execution, procurement represents 70%+ of project CAPEX. Late deliveries stall site commissioning, and small unit-rate drifts across BoM items silently erode project margins. This project automates tracking for:
1. Which **BoM categories** dominate EPC spend (ABC Pareto classification)?
2. Which **vendors** consistently miss delivery commitments or fail quality checks?
3. Where is **Budget vs. Actual Purchase Price Variance (PPV)** leaking margin?
4. How can procurement leadership get an **automated, formatted Excel MIS report** instead of manual spreadsheet pivots?

---

## Executive KPI Summary

| Metric | Value |
| :--- | :--- |
| Total Purchase Orders | **3,400** (SQLite verified) |
| Solar Sites Covered | **20** (Utility-Scale & C&I across 9 states) |
| Approved Vendors | **28** across 7 solar BoM categories |
| Total Actual Spend | **INR 929.01 Cr** |
| Total Budgeted Spend | **INR 926.59 Cr** |
| Net Price Variance (PPV) | **+INR 2.42 Cr** (`+0.26%` over budget) |
| Overall On-Time Delivery (OTD) | **54.6%** (avg delay: `2.27 days`) |
| Avg Quality Rejection Rate | **2.20%** |
| Critical Delayed POs (`>7 days`) | **317 POs** flagged for escalation |
| Top Spend Category | **Solar PV Modules (TOPCon/PERC)** — **66.5%** of total spend |

---

## Visual Analytics & Findings

### 1. ABC Spend Classification (Solar BoM Pareto)
![Solar EPC BoM Spend Pareto](outputs/charts/01_bom_abc_pareto.png)
- **Class A (78.8% of spend):** `Solar PV Modules` (`INR 617 Cr`, `66.5%`) and `Module Mounting Structures` (`INR 115 Cr`, `12.4%`).
- **Class B (15.6% of spend):** `String & Central Inverters` (`INR 70 Cr`), `Transformers & HT Switchgear` (`INR 41 Cr`), and `I&C Services` (`INR 35 Cr`).
- **Class C (5.5% of spend):** `DC & AC Solar Cables` (`INR 34 Cr`) and `BOS & Combiner Boxes` (`INR 17 Cr`).

### 2. Weighted Vendor Performance Scorecard & Risk Matrix
Weights: **OTD (35%) + Quality (30%) + Price Competitiveness (25%) + Delay Reliability (10%)**

![Vendor Risk Matrix](outputs/charts/02_vendor_risk_matrix.png)
- **Tier A (Preferred):** **7 vendors** — top performer `SuryaVolt Supply` (score **88.5**, OTD **79.2%**).
- **Tier B (Approved):** **13 vendors** — steady mid-tier contributors.
- **Tier C (Watchlist):** **8 vendors** — lowest score `KiranPower Supply` (score **32.8**, OTD **10.2%**).

### 3. Quarterly Purchase Price Variance (PPV)
![Quarterly Purchase Price Variance](outputs/charts/03_quarterly_ppv_variance.png)
- Automated variance tracking isolates unfavorable quarters where commodity pricing or vendor spot-buying pushes actual PO values above approved BoM budgets.

### 4. Schedule Bottlenecks by Category
![Delivery Delay Bottlenecks](outputs/charts/04_category_delay_bottlenecks.png)
- **Module Mounting Structures (MMS)** shows the longest average delay (`3.37 days`, OTD `38.1%`), followed by **Solar PV Modules** (`2.78 days`, OTD `47.0%`) — directly threatening civil foundation and string installation schedules.

---

## Automated Excel MIS Report (`openpyxl`)

Running `python3 src/run_analysis.py` automatically builds **`outputs/Solar_Procurement_MIS_Report.xlsx`** with 4 formatted worksheets (borders, auto-filters, rounded numbers, conditional colors):
- **[Download Excel MIS Report (`.xlsx`)](https://github.com/rahir19/solar-epc-procurement-analytics/raw/main/outputs/Solar_Procurement_MIS_Report.xlsx)** *(Note: GitHub does not render `.xlsx` files inline in the browser — click to download and open in Microsoft Excel / Google Sheets, or view the CSV previews directly in [`outputs/tables/`](outputs/tables/).)*
- **`Executive Summary`** — Portfolio spend, PPV, OTD, quality & escalation KPIs
- **`Vendor Scorecard`** — Color-coded `Tier A / B / C` conditional fills across all 28 vendors
- **`BoM ABC & PPV`** — Category spend share, ABC class, budget vs. actual variance
- **`Delayed PO Actions`** — Prioritized list of the top 75 severe delays (`>7 days` late) highlighted for amber/red escalation

---

## Procurement Recommendations

1. **Re-allocate Share Away from Watchlist Vendors:** Shift 25%–30% of volume from `Tier C (Watchlist)` MMS & Module vendors to `Tier A (Preferred)` partners to lift overall OTD toward 75%+.
2. **Pre-book Class-A Commodities Under Rate Contracts:** Lock quarterly price bands for `Solar PV Modules` and `MMS` (together **78.8% of spend**) to prevent unfavorable PPV spikes.
3. **Add Safety Buffer on MMS & Module PO Releases:** Release MMS POs **5–7 days earlier** than current standard lead time so delayed steel deliveries do not block downstream module mounting and I&C crews.

---

## Project Structure

```text
solar-epc-procurement-analytics/
├── data/
│   ├── solar_sites.csv                        # 20 Utility-Scale & C&I solar sites
│   ├── vendors.csv                            # 28 approved BoM vendors
│   ├── purchase_orders.csv                    # 3,400 PO records (Q1 2025 – Q4 2026)
│   └── solar_procurement.db                   # Indexed SQLite DB
├── sql/
│   └── procurement_queries.sql                # ABC spend, vendor risk, PPV & delayed PO SQL
├── src/
│   ├── generate_data.py                       # Reproducible Solar EPC dataset generator
│   └── run_analysis.py                        # Analytics, charts & openpyxl MIS builder
├── outputs/
│   ├── charts/                                # 4 presentation-ready PNG charts
│   ├── tables/                                # ABC, Vendor Scorecard & PPV CSV exports
│   ├── Solar_Procurement_MIS_Report.xlsx      # Auto-generated 4-sheet Excel MIS workbook
│   └── summary_metrics.json                   # Verified KPI snapshot
├── requirements.txt
└── README.md
```

## How to Run Locally

```bash
git clone https://github.com/rahir19/solar-epc-procurement-analytics.git
cd solar-epc-procurement-analytics
pip install -r requirements.txt
python3 src/generate_data.py
python3 src/run_analysis.py
```

---

## Author

**Raghav Ahir** — Data Analytics & Business Analytics Portfolio (Solar EPC & Procurement Domain)  
[GitHub](https://github.com/rahir19)
