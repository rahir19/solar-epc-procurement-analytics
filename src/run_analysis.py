"""Solar EPC Procurement Analytics & Automated Excel MIS Report Generator.

Automates:
1. ABC Spend Classification across Solar BoM categories
2. Weighted Vendor Performance Scorecard (OTD 35%, Quality 30%, Price 25%, Delay 10%)
3. Budget vs. Actual Purchase Price Variance (PPV) trend & category leakage
4. Delayed PO escalation tracker (> 7 days late)
5. Publication-ready PNG charts under ``outputs/charts/``
6. Fully formatted Excel MIS workbook (``outputs/Solar_Procurement_MIS_Report.xlsx``)
   with conditional highlighting, auto-column widths, and executive KPI summary.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "outputs"
CHARTS_DIR = OUTPUT_DIR / "charts"
TABLES_DIR = OUTPUT_DIR / "tables"

SOLAR_AMBER = "#D97706"
NAVY = "#1E3A5F"
TEAL = "#0F766E"
RED = "#DC2626"
SLATE = "#64748B"

sns.set_theme(style="whitegrid", font_scale=1.0)
plt.rcParams.update(
    {
        "figure.facecolor": "white",
        "axes.edgecolor": "#CBD5E1",
        "grid.color": "#E2E8F0",
        "grid.linestyle": "--",
        "grid.alpha": 0.7,
        "savefig.dpi": 200,
    }
)


def compute_category_abc(pos: pd.DataFrame) -> pd.DataFrame:
    cat_df = (
        pos.groupby("bom_category", as_index=False)
        .agg(
            po_count=("po_id", "count"),
            actual_spend_inr=("actual_total_inr", "sum"),
            budget_spend_inr=("budget_total_inr", "sum"),
            ppv_inr=("ppv_inr", "sum"),
            otd_pct=("on_time_flag", lambda s: 100.0 * s.mean()),
            avg_delay_days=("delay_days", "mean"),
            avg_rej_pct=("quality_rejection_pct", "mean"),
        )
        .sort_values("actual_spend_inr", ascending=False)
        .reset_index(drop=True)
    )
    total_spend = cat_df["actual_spend_inr"].sum()
    cat_df["spend_share_pct"] = 100.0 * cat_df["actual_spend_inr"] / total_spend
    cat_df["cum_spend_pct"] = cat_df["spend_share_pct"].cumsum()
    cat_df["ppv_pct"] = 100.0 * cat_df["ppv_inr"] / cat_df["budget_spend_inr"]
    cat_df["abc_class"] = np.where(cat_df["cum_spend_pct"] <= 80.0, "A", np.where(cat_df["cum_spend_pct"] <= 95.0, "B", "C"))
    # Ensure top category is always A even if single share > 80
    cat_df.loc[0, "abc_class"] = "A"
    cat_df.to_csv(TABLES_DIR / "bom_category_abc.csv", index=False)
    return cat_df


def compute_vendor_scorecard(pos: pd.DataFrame, vendors: pd.DataFrame) -> pd.DataFrame:
    v_agg = (
        pos.groupby("vendor_id", as_index=False)
        .agg(
            po_count=("po_id", "count"),
            total_spend_inr=("actual_total_inr", "sum"),
            budget_spend_inr=("budget_total_inr", "sum"),
            otd_pct=("on_time_flag", lambda s: 100.0 * s.mean()),
            avg_delay_days=("delay_days", "mean"),
            avg_rej_pct=("quality_rejection_pct", "mean"),
        )
    )
    v_agg["price_var_pct"] = 100.0 * (v_agg["total_spend_inr"] - v_agg["budget_spend_inr"]) / v_agg["budget_spend_inr"]

    # Normalize each KPI to 0-100 score
    v_agg["otd_score"] = v_agg["otd_pct"].clip(0, 100)
    v_agg["quality_score"] = (100.0 - v_agg["avg_rej_pct"] * 12.0).clip(0, 100)
    v_agg["price_score"] = (100.0 - (v_agg["price_var_pct"] + 3.0) * 10.0).clip(0, 100)
    v_agg["delay_score"] = (100.0 - v_agg["avg_delay_days"] * 8.0).clip(0, 100)

    v_agg["weighted_score"] = (
        0.35 * v_agg["otd_score"]
        + 0.30 * v_agg["quality_score"]
        + 0.25 * v_agg["price_score"]
        + 0.10 * v_agg["delay_score"]
    ).round(1)

    v_agg["vendor_tier"] = np.where(
        v_agg["weighted_score"] >= 75.0,
        "Tier A (Preferred)",
        np.where(v_agg["weighted_score"] >= 60.0, "Tier B (Approved)", "Tier C (Watchlist)"),
    )
    scorecard = vendors.merge(v_agg, on="vendor_id", how="inner").sort_values("weighted_score", ascending=False)
    scorecard.to_csv(TABLES_DIR / "vendor_scorecard.csv", index=False)
    return scorecard


def plot_charts(pos: pd.DataFrame, cat_df: pd.DataFrame, scorecard: pd.DataFrame) -> None:
    # Chart 1: ABC Pareto Spend Chart
    fig, ax1 = plt.subplots(figsize=(11.8, 5.4))
    short_names = [c.replace(" (TOPCon/PERC)", "").replace(" (MMS)", "").replace(" (Civil & Elec)", "") for c in cat_df["bom_category"]]
    x = np.arange(len(cat_df))
    colors = [NAVY if a == "A" else SOLAR_AMBER if a == "B" else SLATE for a in cat_df["abc_class"]]
    bars = ax1.bar(x, cat_df["actual_spend_inr"] / 1e7, color=colors, width=0.62)
    ax1.set_xticks(x)
    ax1.set_xticklabels(short_names, rotation=20, ha="right", fontsize=9, fontweight="bold")
    ax1.set_ylabel("Total Spend (INR Crores)", fontweight="bold", color=NAVY)
    ax1.set_ylim(0, cat_df["actual_spend_inr"].max() / 1e7 * 1.25)
    for bar, cr, cls in zip(bars, cat_df["actual_spend_inr"] / 1e7, cat_df["abc_class"]):
        ax1.text(bar.get_x() + bar.get_width() / 2, cr + 2.5, f"{cr:.0f} Cr\n({cls})", ha="center", fontsize=8, fontweight="bold")

    ax2 = ax1.twinx()
    ax2.plot(x, cat_df["cum_spend_pct"], color=TEAL, marker="o", lw=2.4, label="Cumulative Spend (%)")
    ax2.axhline(80, color=RED, linestyle="--", lw=1.2, alpha=0.75, label="80% ABC Threshold")
    ax2.set_ylabel("Cumulative Spend Share (%)", fontweight="bold", color=TEAL)
    ax2.set_ylim(0, 112)
    ax2.grid(False)
    ax2.legend(loc="center right", frameon=True, fontsize=8.5)

    ax1.set_title("Solar EPC BoM Spend Pareto (ABC Classification)", fontsize=14, fontweight="bold", loc="left", pad=26)
    ax1.text(0.0, 1.025, "Top Class-A categories account for the bulk of procurement spend and budget leverage.", transform=ax1.transAxes, fontsize=9.5, color=SLATE)
    sns.despine(ax=ax1, top=True, right=False)
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "01_bom_abc_pareto.png")
    plt.close(fig)

    # Chart 2: Vendor Scorecard Matrix (OTD vs Quality Rejection)
    fig, ax = plt.subplots(figsize=(11.4, 5.5))
    tier_palette = {"Tier A (Preferred)": TEAL, "Tier B (Approved)": SOLAR_AMBER, "Tier C (Watchlist)": RED}
    for tier, color in tier_palette.items():
        sub = scorecard[scorecard["vendor_tier"] == tier]
        ax.scatter(
            sub["otd_pct"], sub["avg_rej_pct"],
            s=sub["total_spend_inr"] / 1.5e6,
            color=color, alpha=0.82, edgecolors="white", linewidth=1.2, label=tier,
        )
    # Highlight bottom 3 Watchlist vendors with staggered offsets to avoid overlap
    offsets = [(0, -16), (8, 8), (8, -14)]
    for row, off in zip(scorecard.nsmallest(3, "weighted_score").itertuples(index=False), offsets):
        ax.annotate(
            row.vendor_name.replace(" Supply", ""),
            (row.otd_pct, row.avg_rej_pct),
            xytext=off,
            textcoords="offset points",
            fontsize=8,
            fontweight="bold",
            color=RED,
            arrowprops=dict(arrowstyle="-", color=RED, lw=0.7, alpha=0.6),
        )
    ax.axvline(60, color=SLATE, linestyle="--", lw=1, alpha=0.6)
    ax.axhline(3.0, color=SLATE, linestyle="--", lw=1, alpha=0.6)
    ax.set_xlabel("On-Time Delivery Rate (%)", fontweight="bold")
    ax.set_ylabel("Avg Quality Rejection Rate (%)", fontweight="bold")
    leg = ax.legend(loc="upper right", frameon=True, title="Vendor Tier", fontsize=8.5, markerscale=0.45)
    for h in leg.legend_handles:
        h.set_sizes([75])
    ax.set_ylim(0.3, scorecard["avg_rej_pct"].max() * 1.12)
    ax.set_title("Vendor Risk Matrix: On-Time Delivery vs. Quality Rejection", fontsize=14, fontweight="bold", loc="left", pad=26)
    ax.text(0.0, 1.025, "Bubble size represents total PO spend (INR). Watchlist vendors drive schedule delays and rework.", transform=ax.transAxes, fontsize=9.5, color=SLATE)
    sns.despine()
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "02_vendor_risk_matrix.png")
    plt.close(fig)

    # Chart 3: Quarterly Purchase Price Variance (PPV) Trend
    q_df = (
        pos.groupby("po_quarter", as_index=False)
        .agg(budget=("budget_total_inr", "sum"), actual=("actual_total_inr", "sum"), ppv=("ppv_inr", "sum"))
        .sort_values("po_quarter")
    )
    q_df["ppv_pct"] = 100.0 * q_df["ppv"] / q_df["budget"]
    q_df.to_csv(TABLES_DIR / "quarterly_ppv.csv", index=False)

    fig, ax = plt.subplots(figsize=(10.8, 4.9))
    bar_colors = [RED if v > 0 else TEAL for v in q_df["ppv"]]
    bars = ax.bar(q_df["po_quarter"], q_df["ppv"] / 1e5, color=bar_colors, width=0.58)
    ax.axhline(0, color="#0F172A", lw=1.1)
    ax.set_ylabel("Price Variance vs. Budget (INR Lakhs)", fontweight="bold")
    ax.set_title("Quarterly Purchase Price Variance (PPV) — Over vs. Under Budget", fontsize=13.5, fontweight="bold", loc="left", pad=26)
    ax.text(0.0, 1.025, "Red bars = Unfavorable spend above BoM budget; Teal bars = Procurement savings below budget.", transform=ax.transAxes, fontsize=9.5, color=SLATE)
    for bar, val, pct in zip(bars, q_df["ppv"] / 1e5, q_df["ppv_pct"]):
        offset = 18 if val >= 0 else -42
        ax.text(bar.get_x() + bar.get_width() / 2, val + offset, f"{val:+.0f}L\n({pct:+.1f}%)", ha="center", fontsize=8, fontweight="bold")
    ymin, ymax = q_df["ppv"].min() / 1e5, q_df["ppv"].max() / 1e5
    ax.set_ylim(min(-120, ymin * 1.45), max(120, ymax * 1.32))
    sns.despine()
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "03_quarterly_ppv_variance.png")
    plt.close(fig)

    # Chart 4: Average Delay Days by Category (Schedule Bottleneck)
    d_cat = cat_df.sort_values("avg_delay_days", ascending=True)
    d_names = [c.replace(" (TOPCon/PERC)", "").replace(" (MMS)", "").replace(" (Civil & Elec)", "") for c in d_cat["bom_category"]]
    fig, ax = plt.subplots(figsize=(10.5, 4.9))
    b = ax.barh(d_names, d_cat["avg_delay_days"], color=SOLAR_AMBER, height=0.6)
    ax.set_xlabel("Average Delivery Delay Beyond Promised Date (Days)", fontweight="bold")
    ax.set_xlim(0, d_cat["avg_delay_days"].max() * 1.25)
    for bar, days, otd in zip(b, d_cat["avg_delay_days"], d_cat["otd_pct"]):
        ax.text(days + 0.12, bar.get_y() + bar.get_height() / 2, f"{days:.2f} days  (OTD: {otd:.1f}%)", va="center", fontsize=8.5, fontweight="bold")
    ax.set_title("Delivery Delay Bottlenecks by Solar BoM Category", fontsize=13.5, fontweight="bold", loc="left", pad=26)
    ax.text(0.0, 1.025, "High-lead-time equipment categories require earlier PO release and buffer stock tracking.", transform=ax.transAxes, fontsize=9.5, color=SLATE)
    sns.despine()
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "04_category_delay_bottlenecks.png")
    plt.close(fig)


def build_excel_mis_report(
    pos: pd.DataFrame,
    sites: pd.DataFrame,
    vendors: pd.DataFrame,
    cat_df: pd.DataFrame,
    scorecard: pd.DataFrame,
    out_path: Path,
) -> None:
    """Generate a cleanly formatted executive Excel MIS report with openpyxl."""
    from openpyxl.styles import Border, Side

    delayed = (
        pos[pos["delay_days"] > 7]
        .merge(sites[["site_id", "site_name", "state"]], on="site_id", how="left")
        .merge(vendors[["vendor_id", "vendor_name"]], on="vendor_id", how="left")
        .sort_values(["delay_days", "actual_total_inr"], ascending=[False, False])
        .head(75)
        .copy()
    )
    delayed["po_value_lakhs"] = (delayed["actual_total_inr"] / 1e5).round(2)
    delayed = delayed[
        ["po_id", "site_name", "state", "vendor_name", "bom_category", "promised_date", "delivered_date", "delay_days", "po_value_lakhs", "quality_rejection_pct"]
    ].rename(
        columns={
            "po_id": "PO ID",
            "site_name": "Solar Site",
            "state": "State",
            "vendor_name": "Vendor Name",
            "bom_category": "BoM Category",
            "promised_date": "Promised Date",
            "delivered_date": "Delivered Date",
            "delay_days": "Delay (Days)",
            "po_value_lakhs": "PO Value (INR L)",
            "quality_rejection_pct": "Rejection (%)",
        }
    )

    exec_kpi = pd.DataFrame(
        [
            {"KPI Metric": "Total Purchase Orders", "Value": int(len(pos))},
            {"KPI Metric": "Solar Sites Covered", "Value": int(pos["site_id"].nunique())},
            {"KPI Metric": "Approved Vendors", "Value": int(pos["vendor_id"].nunique())},
            {"KPI Metric": "Total Actual Spend (INR Cr)", "Value": round(float(pos["actual_total_inr"].sum() / 1e7), 2)},
            {"KPI Metric": "Total Budgeted Spend (INR Cr)", "Value": round(float(pos["budget_total_inr"].sum() / 1e7), 2)},
            {"KPI Metric": "Net Price Variance (INR Lakhs)", "Value": round(float(pos["ppv_inr"].sum() / 1e5), 2)},
            {"KPI Metric": "Overall On-Time Delivery (%)", "Value": round(float(pos["on_time_flag"].mean() * 100), 2)},
            {"KPI Metric": "Average Quality Rejection (%)", "Value": round(float(pos["quality_rejection_pct"].mean()), 2)},
            {"KPI Metric": "Critical Delayed POs (>7 days)", "Value": int((pos["delay_days"] > 7).sum())},
        ]
    )

    v_out = scorecard[
        ["vendor_id", "vendor_name", "primary_category", "payment_terms", "po_count", "total_spend_inr", "otd_pct", "avg_delay_days", "avg_rej_pct", "price_var_pct", "weighted_score", "vendor_tier"]
    ].copy()
    v_out["total_spend_cr"] = (v_out["total_spend_inr"] / 1e7).round(2)
    v_out = v_out.drop(columns=["total_spend_inr"])
    for col in ["otd_pct", "avg_delay_days", "avg_rej_pct", "price_var_pct", "weighted_score"]:
        v_out[col] = v_out[col].round(2)
    v_out = v_out.rename(
        columns={
            "vendor_id": "Vendor ID",
            "vendor_name": "Vendor Name",
            "primary_category": "BoM Category",
            "payment_terms": "Payment Terms",
            "po_count": "PO Count",
            "total_spend_cr": "Total Spend (INR Cr)",
            "otd_pct": "OTD (%)",
            "avg_delay_days": "Avg Delay (Days)",
            "avg_rej_pct": "Quality Rej (%)",
            "price_var_pct": "Price Var (%)",
            "weighted_score": "Score (0-100)",
            "vendor_tier": "Vendor Tier",
        }
    )

    c_out = cat_df.copy()
    c_out["actual_spend_cr"] = (c_out["actual_spend_inr"] / 1e7).round(2)
    c_out["budget_spend_cr"] = (c_out["budget_spend_inr"] / 1e7).round(2)
    c_out["ppv_lakhs"] = (c_out["ppv_inr"] / 1e5).round(2)
    for col in ["spend_share_pct", "ppv_pct", "otd_pct", "avg_delay_days", "avg_rej_pct"]:
        c_out[col] = c_out[col].round(2)
    c_out = c_out[
        ["abc_class", "bom_category", "po_count", "actual_spend_cr", "budget_spend_cr", "spend_share_pct", "ppv_lakhs", "ppv_pct", "otd_pct", "avg_delay_days", "avg_rej_pct"]
    ].rename(
        columns={
            "abc_class": "ABC Class",
            "bom_category": "BoM Category",
            "po_count": "PO Count",
            "actual_spend_cr": "Actual Spend (INR Cr)",
            "budget_spend_cr": "Budget Spend (INR Cr)",
            "spend_share_pct": "Spend Share (%)",
            "ppv_lakhs": "PPV (INR L)",
            "ppv_pct": "PPV (%)",
            "otd_pct": "OTD (%)",
            "avg_delay_days": "Avg Delay (Days)",
            "avg_rej_pct": "Quality Rej (%)",
        }
    )

    header_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    green_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    amber_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    red_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        exec_kpi.to_excel(writer, sheet_name="Executive Summary", index=False)
        v_out.to_excel(writer, sheet_name="Vendor Scorecard", index=False)
        c_out.to_excel(writer, sheet_name="BoM ABC & PPV", index=False)
        delayed.to_excel(writer, sheet_name="Delayed PO Actions", index=False)

        wb = writer.book
        for ws in wb.worksheets:
            ws.freeze_panes = "A2"
            ws.views.sheetView[0].showGridLines = True
            ws.row_dimensions[1].height = 24
            for col_idx in range(1, ws.max_column + 1):
                cell = ws.cell(row=1, column=col_idx)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cell.border = border
                max_len = max(len(str(ws.cell(row=r, column=col_idx).value or "")) for r in range(1, min(ws.max_row + 1, 100)))
                ws.column_dimensions[get_column_letter(col_idx)].width = min(40, max(14, max_len + 4))

            for r in range(2, ws.max_row + 1):
                ws.row_dimensions[r].height = 19
                for c in range(1, ws.max_column + 1):
                    cell = ws.cell(row=r, column=c)
                    cell.border = border
                    if r % 2 == 0:
                        cell.fill = zebra_fill
                    if isinstance(cell.value, float):
                        cell.number_format = "#,##0.00"
                        cell.alignment = Alignment(horizontal="right", vertical="center")
                    elif isinstance(cell.value, int):
                        cell.number_format = "#,##0"
                        cell.alignment = Alignment(horizontal="right", vertical="center")
                    else:
                        cell.alignment = Alignment(horizontal="left", vertical="center")

        # Conditional fills on Vendor Tier column
        vs = wb["Vendor Scorecard"]
        tier_col = v_out.columns.get_loc("Vendor Tier") + 1
        for r in range(2, vs.max_row + 1):
            val = str(vs.cell(row=r, column=tier_col).value)
            fill = green_fill if "Tier A" in val else amber_fill if "Tier B" in val else red_fill
            vs.cell(row=r, column=tier_col).fill = fill
            vs.cell(row=r, column=tier_col).alignment = Alignment(horizontal="center", vertical="center")

        # Highlight severe delays (>= 14 days) on Delayed PO sheet
        ds = wb["Delayed PO Actions"]
        d_col = delayed.columns.get_loc("Delay (Days)") + 1
        for r in range(2, ds.max_row + 1):
            days = float(ds.cell(row=r, column=d_col).value or 0)
            ds.cell(row=r, column=d_col).fill = red_fill if days >= 14 else amber_fill
            ds.cell(row=r, column=d_col).alignment = Alignment(horizontal="center", vertical="center")

        # AutoFilter on data sheets
        for name in ["Vendor Scorecard", "BoM ABC & PPV", "Delayed PO Actions"]:
            ws = wb[name]
            ws.auto_filter.ref = ws.dimensions


def main() -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)

    sites = pd.read_csv(DATA_DIR / "solar_sites.csv")
    vendors = pd.read_csv(DATA_DIR / "vendors.csv")
    pos = pd.read_csv(DATA_DIR / "purchase_orders.csv")

    cat_df = compute_category_abc(pos)
    scorecard = compute_vendor_scorecard(pos, vendors)
    plot_charts(pos, cat_df, scorecard)

    excel_path = OUTPUT_DIR / "Solar_Procurement_MIS_Report.xlsx"
    build_excel_mis_report(pos, sites, vendors, cat_df, scorecard, excel_path)

    # Run SQLite sanity check
    with sqlite3.connect(DATA_DIR / "solar_procurement.db") as conn:
        sql_total = conn.execute("SELECT COUNT(*), ROUND(SUM(actual_total_inr)/1e7, 2) FROM purchase_orders").fetchone()

    top_cat = cat_df.iloc[0]
    worst_vendor = scorecard.iloc[-1]
    best_vendor = scorecard.iloc[0]
    tier_counts = scorecard["vendor_tier"].value_counts().to_dict()

    summary = {
        "total_pos": int(len(pos)),
        "sqlite_verified_pos": int(sql_total[0]),
        "solar_sites": int(len(sites)),
        "active_vendors": int(len(vendors)),
        "total_actual_spend_cr": round(float(pos["actual_total_inr"].sum() / 1e7), 2),
        "total_budget_spend_cr": round(float(pos["budget_total_inr"].sum() / 1e7), 2),
        "net_ppv_lakhs": round(float(pos["ppv_inr"].sum() / 1e5), 2),
        "net_ppv_pct": round(float(100.0 * pos["ppv_inr"].sum() / pos["budget_total_inr"].sum()), 2),
        "overall_otd_pct": round(float(pos["on_time_flag"].mean() * 100), 1),
        "avg_delay_days": round(float(pos["delay_days"].mean()), 2),
        "avg_quality_rejection_pct": round(float(pos["quality_rejection_pct"].mean()), 2),
        "critical_delayed_pos_gt7d": int((pos["delay_days"] > 7).sum()),
        "top_spend_category": str(top_cat["bom_category"]),
        "top_spend_category_share_pct": round(float(top_cat["spend_share_pct"]), 1),
        "class_a_categories": int((cat_df["abc_class"] == "A").sum()),
        "vendor_tiers": {k: int(v) for k, v in tier_counts.items()},
        "best_vendor": {"name": str(best_vendor["vendor_name"]), "score": float(best_vendor["weighted_score"]), "otd_pct": round(float(best_vendor["otd_pct"]), 1)},
        "watchlist_worst_vendor": {"name": str(worst_vendor["vendor_name"]), "score": float(worst_vendor["weighted_score"]), "otd_pct": round(float(worst_vendor["otd_pct"]), 1)},
        "excel_mis_report": str(excel_path.name),
    }

    with open(OUTPUT_DIR / "summary_metrics.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(json.dumps(summary, indent=2))
    print(f"Generated Excel MIS Report: {excel_path}")


if __name__ == "__main__":
    main()
