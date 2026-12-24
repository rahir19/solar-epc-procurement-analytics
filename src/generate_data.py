"""Generate a reproducible synthetic Solar EPC procurement dataset.

Models typical Indian Solar EPC procurement operations (inspired by utility-scale
and C&I solar projects) WITHOUT using any real or confidential company data.

Creates:
- ``data/solar_sites.csv``: 20 utility-scale & C&I solar sites across India.
- ``data/vendors.csv``: 28 approved BoM vendors across 7 solar categories.
- ``data/purchase_orders.csv``: ~3,400 POs spanning Q1 2025 – Q4 2026 with
  realistic unit prices, budgeted BoM rates, GST, lead times, delays, and
  quality rejection rates.
- ``data/solar_procurement.db``: Indexed SQLite DB for SQL analytics.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
SEED = 2027


STATES = [
    ("Gujarat", "Kutch", "Utility-Scale"),
    ("Gujarat", "Surendranagar", "Utility-Scale"),
    ("Gujarat", "Rajkot", "C&I"),
    ("Gujarat", "Bharuch", "C&I"),
    ("Rajasthan", "Bikaner", "Utility-Scale"),
    ("Rajasthan", "Jaisalmer", "Utility-Scale"),
    ("Rajasthan", "Jodhpur", "Utility-Scale"),
    ("Rajasthan", "Barmer", "C&I"),
    ("Maharashtra", "Solapur", "Utility-Scale"),
    ("Maharashtra", "Pune", "C&I"),
    ("Maharashtra", "Nagpur", "C&I"),
    ("Madhya Pradesh", "Rewa", "Utility-Scale"),
    ("Madhya Pradesh", "Indore", "C&I"),
    ("Karnataka", "Tumkur", "Utility-Scale"),
    ("Karnataka", "Hubballi", "C&I"),
    ("Tamil Nadu", "Tirunelveli", "Utility-Scale"),
    ("Tamil Nadu", "Coimbatore", "C&I"),
    ("Telangana", "Warangal", "Utility-Scale"),
    ("Andhra Pradesh", "Anantapur", "Utility-Scale"),
    ("Uttar Pradesh", "Jhansi", "C&I"),
]

# Realistic Solar EPC BoM categories (unit costs in INR)
BOM_CONFIG = {
    "Solar PV Modules (TOPCon/PERC)": {
        "po_share": 0.19, "unit": "kWp", "qty_range": (250, 1200),
        "budget_unit": 15800.0, "std_lead": 28, "gst_pct": 12, "vendors": 5,
    },
    "String & Central Inverters": {
        "po_share": 0.14, "unit": "Units", "qty_range": (2, 12),
        "budget_unit": 245000.0, "std_lead": 24, "gst_pct": 12, "vendors": 4,
    },
    "Module Mounting Structures (MMS)": {
        "po_share": 0.15, "unit": "MT", "qty_range": (12, 65),
        "budget_unit": 74000.0, "std_lead": 21, "gst_pct": 18, "vendors": 4,
    },
    "DC & AC Solar Cables": {
        "po_share": 0.16, "unit": "km", "qty_range": (2, 14),
        "budget_unit": 92000.0, "std_lead": 14, "gst_pct": 18, "vendors": 4,
    },
    "Transformers & HT Switchgear": {
        "po_share": 0.11, "unit": "Sets", "qty_range": (1, 4),
        "budget_unit": 510000.0, "std_lead": 35, "gst_pct": 18, "vendors": 3,
    },
    "BOS & Combiner Boxes": {
        "po_share": 0.15, "unit": "Lots", "qty_range": (3, 15),
        "budget_unit": 48000.0, "std_lead": 12, "gst_pct": 18, "vendors": 4,
    },
    "I&C Services (Civil & Elec)": {
        "po_share": 0.10, "unit": "MWp", "qty_range": (1, 5),
        "budget_unit": 420000.0, "std_lead": 18, "gst_pct": 18, "vendors": 4,
    },
}

VENDOR_PREFIXES = [
    "SuryaVolt", "HeliosGrid", "SolarisEdge", "SunPeak", "ApexRenew", "KiranPower",
    "NovaSteel", "VoltEdge", "TerraStruct", "IndusCable", "ShaktiGrid", "GreenCore",
    "AetherEnergy", "BreezeLine", "PrimeMMS", "OhmTech", "EcoSwitch", "RadiantBOS",
    "ZenithSolar", "TridentPower", "DeccanEnergy", "WestCoast", "GatiInfra", "VayuVolt",
    "AravalliSteel", "MetroCable", "PeakPower", "NarmadaEPC",
]


def generate_sites(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for idx, (state, city, seg) in enumerate(STATES, start=1):
        cap_mw = float(rng.choice([20, 35, 50, 65, 80]) if seg == "Utility-Scale" else rng.choice([2, 4, 6, 8, 12]))
        rows.append(
            {
                "site_id": f"SITE-{idx:02d}",
                "site_name": f"{city} Solar Park {idx:02d}",
                "city": city,
                "state": state,
                "segment": seg,
                "capacity_mw_dc": cap_mw,
            }
        )
    return pd.DataFrame(rows)


def generate_vendors(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    v_idx = 1
    for cat, cfg in BOM_CONFIG.items():
        for j in range(cfg["vendors"]):
            # Mix of reliable Tier-A, average, and lagging vendors
            tier_profile = rng.choice(["strong", "mid", "lagging"], p=[0.35, 0.45, 0.20])
            if tier_profile == "strong":
                delay_bias = -4.2
                rej_base = 0.6
                price_bias = -0.018
            elif tier_profile == "mid":
                delay_bias = -1.2
                rej_base = 1.6
                price_bias = 0.008
            else:
                delay_bias = 4.5
                rej_base = 4.2
                price_bias = 0.032

            rows.append(
                {
                    "vendor_id": f"VND-{v_idx:03d}",
                    "vendor_name": f"{VENDOR_PREFIXES[(v_idx - 1) % len(VENDOR_PREFIXES)]} Supply",
                    "primary_category": cat,
                    "payment_terms": str(rng.choice(["Net 30", "Net 45", "Net 60", "20% Adv / 80% LC"], p=[0.30, 0.35, 0.20, 0.15])),
                    "base_delay_bias": round(delay_bias, 2),
                    "base_rej_pct": round(rej_base, 2),
                    "base_price_bias": round(price_bias, 4),
                }
            )
            v_idx += 1
    return pd.DataFrame(rows)


def generate_purchase_orders(
    rng: np.random.Generator, sites: pd.DataFrame, vendors: pd.DataFrame, n_pos: int = 3400
) -> pd.DataFrame:
    cats = list(BOM_CONFIG.keys())
    cat_probs = np.array([BOM_CONFIG[c]["po_share"] for c in cats])
    cat_probs /= cat_probs.sum()

    start_date = pd.Timestamp("2025-01-01")
    end_span = 680

    # Utility-scale sites generate slightly more POs
    site_weights = np.where(sites["segment"] == "Utility-Scale", 1.4, 0.8)
    site_weights /= site_weights.sum()

    vendor_by_cat = {c: vendors[vendors["primary_category"] == c].reset_index(drop=True) for c in cats}

    rows = []
    for i in range(1, n_pos + 1):
        cat = str(rng.choice(cats, p=cat_probs))
        cfg = BOM_CONFIG[cat]
        site_row = sites.iloc[int(rng.choice(len(sites), p=site_weights))]
        v_df = vendor_by_cat[cat]
        v_row = v_df.iloc[int(rng.integers(0, len(v_df)))]

        po_date = start_date + pd.Timedelta(days=int(rng.integers(0, end_span)))
        po_quarter = f"{po_date.year}-Q{((po_date.month - 1) // 3) + 1}"

        # Scale quantity by site segment
        q_lo, q_hi = cfg["qty_range"]
        qty = int(rng.integers(q_lo, q_hi + 1))
        if site_row["segment"] == "C&I":
            qty = max(1, int(round(qty * 0.45)))

        # Slight commodity price volatility (e.g., copper cable & module price swings)
        season_adj = 0.025 if (po_date.month in (3, 4, 5) and "Cable" in cat) else 0.0
        if po_date.year == 2026 and "Module" in cat:
            season_adj -= 0.028  # slight module price softening in 2026

        budget_unit = cfg["budget_unit"]
        actual_unit = round(budget_unit * (1.0 + v_row["base_price_bias"] + season_adj + rng.normal(0, 0.038)), 2)
        actual_unit = max(budget_unit * 0.82, actual_unit)

        budget_total = round(qty * budget_unit, 2)
        actual_total = round(qty * actual_unit, 2)
        gst_inr = round(actual_total * cfg["gst_pct"] / 100.0, 2)

        promised_lead = int(np.clip(round(rng.normal(cfg["std_lead"], 3.5)), 7, 55))
        delay_days = int(max(0, round(rng.normal(v_row["base_delay_bias"], 4.2))))
        # Occasional monsoon transport delays (Jul-Aug)
        if po_date.month in (7, 8) and rng.random() < 0.25:
            delay_days += int(rng.integers(3, 10))

        promised_date = po_date + pd.Timedelta(days=promised_lead)
        delivered_date = promised_date + pd.Timedelta(days=delay_days)
        on_time_flag = 1 if delay_days == 0 else 0

        rej_pct = float(np.clip(rng.normal(v_row["base_rej_pct"], 1.3), 0.0, 14.0))
        rej_pct = round(rej_pct, 2)

        rows.append(
            {
                "po_id": f"PO-{i:05d}",
                "po_date": po_date.strftime("%Y-%m-%d"),
                "po_quarter": po_quarter,
                "site_id": site_row["site_id"],
                "vendor_id": v_row["vendor_id"],
                "bom_category": cat,
                "unit": cfg["unit"],
                "quantity": qty,
                "budget_unit_inr": budget_unit,
                "actual_unit_inr": actual_unit,
                "budget_total_inr": budget_total,
                "actual_total_inr": actual_total,
                "gst_pct": cfg["gst_pct"],
                "gst_inr": gst_inr,
                "ppv_inr": round(actual_total - budget_total, 2),
                "promised_lead_days": promised_lead,
                "actual_lead_days": promised_lead + delay_days,
                "promised_date": promised_date.strftime("%Y-%m-%d"),
                "delivered_date": delivered_date.strftime("%Y-%m-%d"),
                "delay_days": delay_days,
                "on_time_flag": on_time_flag,
                "quality_rejection_pct": rej_pct,
            }
        )

    return pd.DataFrame(rows).sort_values("po_date").reset_index(drop=True)


def save_sqlite(sites: pd.DataFrame, vendors: pd.DataFrame, pos: pd.DataFrame, db_path: Path) -> None:
    if db_path.exists():
        db_path.unlink()
    with sqlite3.connect(db_path) as conn:
        sites.to_sql("solar_sites", conn, index=False)
        vendors.drop(columns=["base_delay_bias", "base_rej_pct", "base_price_bias"]).to_sql("vendors", conn, index=False)
        pos.to_sql("purchase_orders", conn, index=False)
        conn.execute("CREATE INDEX idx_po_vendor ON purchase_orders(vendor_id);")
        conn.execute("CREATE INDEX idx_po_site ON purchase_orders(site_id);")
        conn.execute("CREATE INDEX idx_po_cat ON purchase_orders(bom_category);")


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    sites = generate_sites(rng)
    vendors = generate_vendors(rng)
    pos = generate_purchase_orders(rng, sites, vendors, n_pos=3400)

    sites.to_csv(DATA_DIR / "solar_sites.csv", index=False)
    vendors.drop(columns=["base_delay_bias", "base_rej_pct", "base_price_bias"]).to_csv(DATA_DIR / "vendors.csv", index=False)
    pos.to_csv(DATA_DIR / "purchase_orders.csv", index=False)
    save_sqlite(sites, vendors, pos, DATA_DIR / "solar_procurement.db")

    print(f"Generated {len(sites)} solar sites, {len(vendors)} vendors, and {len(pos):,} purchase orders.")
    print(f"Total Spend: INR {pos['actual_total_inr'].sum() / 1e7:.2f} Cr | OTD: {pos['on_time_flag'].mean() * 100:.1f}%")


if __name__ == "__main__":
    main()
