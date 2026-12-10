-- Independent re-computation of the headline numbers in SQL (SQLite dialect).
--
-- scripts/cross_validate.py loads data/raw/hotels.csv into a table `bookings` with every column
-- stored as TEXT (exactly as in the file, no pandas involved), adds a helper view, runs each
-- query below and compares the answers with the pandas pipeline's result files.
-- Each query starts with a line `-- name: <query_name>`.
--
-- Definitions (identical to the pipeline, written independently):
--   cancellation rate   = rows with is_canceled = 1 (cancelled + no-show) / rows
--   de-duplicated table = SELECT DISTINCT over all 32 columns
--   booked revenue      = adr * (stays_in_weekend_nights + stays_in_week_nights),
--                         only where 0 <= adr <= 1000 (two invalid ADR values excluded)
--   revenue at risk     = booked revenue of rows with is_canceled = 1
--   latest period       = arrivals 2016-09-01 to 2017-08-31

-- name: create_view
CREATE VIEW b AS
SELECT
    hotel,
    CAST(is_canceled AS INTEGER) AS cancelled,
    CAST(lead_time AS INTEGER) AS lead_time,
    deposit_type,
    reservation_status,
    reservation_status_date,
    CAST(adr AS REAL) AS adr,
    CAST(stays_in_weekend_nights AS INTEGER) + CAST(stays_in_week_nights AS INTEGER) AS nights,
    arrival_date_year || '-' ||
    CASE arrival_date_month
        WHEN 'January' THEN '01' WHEN 'February' THEN '02' WHEN 'March' THEN '03'
        WHEN 'April' THEN '04' WHEN 'May' THEN '05' WHEN 'June' THEN '06'
        WHEN 'July' THEN '07' WHEN 'August' THEN '08' WHEN 'September' THEN '09'
        WHEN 'October' THEN '10' WHEN 'November' THEN '11' WHEN 'December' THEN '12'
    END || '-' || printf('%02d', CAST(arrival_date_day_of_month AS INTEGER)) AS arrival_date
FROM bookings;

-- name: rates_by_hotel
SELECT hotel, COUNT(*) AS bookings, SUM(cancelled) AS cancelled, 1.0 * SUM(cancelled) / COUNT(*) AS rate
FROM b GROUP BY hotel
UNION ALL
SELECT 'Both hotels', COUNT(*), SUM(cancelled), 1.0 * SUM(cancelled) / COUNT(*) FROM b;

-- name: rates_by_hotel_dedup
WITH d AS (SELECT DISTINCT * FROM bookings)
SELECT hotel, COUNT(*) AS bookings, SUM(CAST(is_canceled AS INTEGER)) AS cancelled,
       1.0 * SUM(CAST(is_canceled AS INTEGER)) / COUNT(*) AS rate
FROM d GROUP BY hotel
UNION ALL
SELECT 'Both hotels', COUNT(*), SUM(CAST(is_canceled AS INTEGER)),
       1.0 * SUM(CAST(is_canceled AS INTEGER)) / COUNT(*) FROM d;

-- name: revenue_at_risk_latest
WITH r AS (
    SELECT hotel, cancelled, adr * nights AS revenue
    FROM b
    WHERE arrival_date BETWEEN '2016-09-01' AND '2017-08-31' AND adr BETWEEN 0 AND 1000
)
SELECT hotel, SUM(revenue) AS booked_revenue, SUM(revenue * cancelled) AS revenue_at_risk,
       SUM(revenue * cancelled) / SUM(revenue) AS share_at_risk
FROM r GROUP BY hotel
UNION ALL
SELECT 'Both hotels', SUM(revenue), SUM(revenue * cancelled), SUM(revenue * cancelled) / SUM(revenue) FROM r;

-- name: revenue_at_risk_latest_dedup
WITH d AS (SELECT DISTINCT * FROM bookings),
r AS (
    SELECT d.hotel, CAST(d.is_canceled AS INTEGER) AS cancelled,
           CAST(d.adr AS REAL) * (CAST(d.stays_in_weekend_nights AS INTEGER) + CAST(d.stays_in_week_nights AS INTEGER)) AS revenue,
           d.arrival_date_year || '-' ||
           CASE d.arrival_date_month
               WHEN 'January' THEN '01' WHEN 'February' THEN '02' WHEN 'March' THEN '03'
               WHEN 'April' THEN '04' WHEN 'May' THEN '05' WHEN 'June' THEN '06'
               WHEN 'July' THEN '07' WHEN 'August' THEN '08' WHEN 'September' THEN '09'
               WHEN 'October' THEN '10' WHEN 'November' THEN '11' WHEN 'December' THEN '12'
           END || '-' || printf('%02d', CAST(d.arrival_date_day_of_month AS INTEGER)) AS arrival_date
    FROM d
    WHERE CAST(d.adr AS REAL) BETWEEN 0 AND 1000
)
SELECT 'Both hotels' AS hotel, SUM(revenue * cancelled) AS revenue_at_risk
FROM r WHERE arrival_date BETWEEN '2016-09-01' AND '2017-08-31';

-- name: revenue_by_timing_latest
WITH r AS (
    SELECT adr * nights AS revenue,
           CASE
               WHEN reservation_status = 'No-Show' THEN 'No-show'
               WHEN julianday(arrival_date) - julianday(reservation_status_date) > 90 THEN '>90 days'
               WHEN julianday(arrival_date) - julianday(reservation_status_date) >= 31 THEN '31-90 days'
               WHEN julianday(arrival_date) - julianday(reservation_status_date) >= 8 THEN '8-30 days'
               WHEN julianday(arrival_date) - julianday(reservation_status_date) >= 1 THEN '1-7 days'
               ELSE 'Same day'
           END AS cancel_timing
    FROM b
    WHERE cancelled = 1 AND arrival_date BETWEEN '2016-09-01' AND '2017-08-31' AND adr BETWEEN 0 AND 1000
)
SELECT cancel_timing, SUM(revenue) / (SELECT SUM(revenue) FROM r) AS share_of_hotel_at_risk
FROM r GROUP BY cancel_timing;

-- name: non_refund
SELECT deposit_type, COUNT(*) AS bookings, 1.0 * SUM(cancelled) / COUNT(*) AS cancellation_rate
FROM b WHERE deposit_type IN ('Non Refund', 'No Deposit') GROUP BY deposit_type;

-- name: lead_time_rates
SELECT hotel,
       CASE WHEN lead_time <= 7 THEN '0-7' WHEN lead_time BETWEEN 181 AND 365 THEN '181-365' END AS lead_time_band,
       1.0 * SUM(cancelled) / COUNT(*) AS rate
FROM b
WHERE lead_time <= 7 OR lead_time BETWEEN 181 AND 365
GROUP BY hotel, lead_time_band;
