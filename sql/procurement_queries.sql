-- =============================================================================
-- Solar EPC Procurement Analytics — Analytical SQL Queries (SQLite)
-- Database: data/solar_procurement.db
-- Author: Raghav Ahir
-- =============================================================================

-- 1. Executive Procurement Spend & PPV Summary
SELECT
    COUNT(DISTINCT po_id) AS total_pos,
    COUNT(DISTINCT vendor_id) AS active_vendors,
    COUNT(DISTINCT site_id) AS solar_sites,
    ROUND(SUM(actual_total_inr) / 1e7, 2) AS total_spend_cr,
    ROUND(SUM(budget_total_inr) / 1e7, 2) AS budget_spend_cr,
    ROUND((SUM(actual_total_inr) - SUM(budget_total_inr)) / 1e5, 2) AS net_ppv_lakhs,
    ROUND(100.0 * (SUM(actual_total_inr) - SUM(budget_total_inr)) / SUM(budget_total_inr), 2) AS ppv_pct,
    ROUND(100.0 * AVG(on_time_flag), 2) AS on_time_delivery_pct
FROM purchase_orders;

-- 2. ABC Spend Classification by Solar BoM Category
WITH cat_spend AS (
    SELECT
        bom_category,
        COUNT(*) AS po_count,
        SUM(actual_total_inr) AS spend_inr,
        SUM(actual_total_inr - budget_total_inr) AS variance_inr,
        AVG(delay_days) AS avg_delay_days,
        AVG(quality_rejection_pct) AS avg_rej_pct
    FROM purchase_orders
    GROUP BY bom_category
)
SELECT
    bom_category,
    po_count,
    ROUND(spend_inr / 1e7, 2) AS spend_cr,
    ROUND(100.0 * spend_inr / (SELECT SUM(spend_inr) FROM cat_spend), 2) AS spend_share_pct,
    ROUND(variance_inr / 1e5, 2) AS ppv_lakhs,
    ROUND(avg_delay_days, 2) AS avg_delay_days,
    ROUND(avg_rej_pct, 2) AS avg_quality_rej_pct
FROM cat_spend
ORDER BY spend_inr DESC;

-- 3. Highest Risk Vendors (Repeated Delays & Quality Rejections)
SELECT
    v.vendor_id,
    v.vendor_name,
    v.primary_category,
    COUNT(p.po_id) AS po_count,
    ROUND(SUM(p.actual_total_inr) / 1e5, 2) AS spend_lakhs,
    ROUND(100.0 * AVG(p.on_time_flag), 1) AS otd_pct,
    ROUND(AVG(p.delay_days), 2) AS avg_delay_days,
    ROUND(AVG(p.quality_rejection_pct), 2) AS avg_rej_pct
FROM purchase_orders p
JOIN vendors v ON p.vendor_id = v.vendor_id
GROUP BY v.vendor_id, v.vendor_name, v.primary_category
HAVING COUNT(p.po_id) >= 30
ORDER BY otd_pct ASC
LIMIT 10;

-- 4. Delayed POs Impacting Active Utility-Scale Sites (> 7 Days Late)
SELECT
    p.po_id,
    s.site_name,
    s.state,
    v.vendor_name,
    p.bom_category,
    p.promised_date,
    p.delivered_date,
    p.delay_days,
    ROUND(p.actual_total_inr / 1e5, 2) AS po_value_lakhs
FROM purchase_orders p
JOIN solar_sites s ON p.site_id = s.site_id
JOIN vendors v ON p.vendor_id = v.vendor_id
WHERE p.delay_days > 7
ORDER BY p.delay_days DESC, p.actual_total_inr DESC
LIMIT 20;

-- 5. Quarterly Purchase Price Variance (PPV) Trend
SELECT
    po_quarter,
    COUNT(*) AS po_count,
    ROUND(SUM(budget_total_inr) / 1e7, 2) AS budget_cr,
    ROUND(SUM(actual_total_inr) / 1e7, 2) AS actual_cr,
    ROUND(SUM(actual_total_inr - budget_total_inr) / 1e5, 2) AS ppv_lakhs,
    ROUND(100.0 * (SUM(actual_total_inr) - SUM(budget_total_inr)) / SUM(budget_total_inr), 2) AS ppv_pct
FROM purchase_orders
GROUP BY po_quarter
ORDER BY po_quarter;
