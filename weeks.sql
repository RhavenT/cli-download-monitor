-- Last three complete seven-day periods of each month.
-- Require all 21 distinct dates and compare adjacent calendar months only.
WITH window_days AS (
  SELECT tool, day, downloads, substr(day, 1, 7) AS month
  FROM daily
  WHERE day >= date(day, 'start of month', '+1 month', '-21 days')
), weeks AS (
  SELECT tool, month, min(day) AS start_day, max(day) AS end_day,
         sum(downloads) AS volume
  FROM window_days
  GROUP BY tool, month
  HAVING count(*) = 21 AND count(DISTINCT day) = 21
)
SELECT a.tool, a.month, a.start_day, a.end_day, a.volume,
       p.volume AS prev_volume,
       1.0 * a.volume / nullif(p.volume, 0) - 1 AS growth
FROM weeks a
LEFT JOIN weeks p ON p.tool = a.tool
 AND p.month = strftime('%Y-%m', a.month || '-01', '-1 month')
ORDER BY a.tool, a.month;
