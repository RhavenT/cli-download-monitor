-- Split each change at three alternative cutoffs. Positive changes mean growth.
-- daily has one row per tool and calendar date. monthly is the output of monthly.sql.
WITH cut(k) AS (VALUES (5),(6),(7)),
parts AS (
  SELECT tool, substr(day,1,7) AS month, k,
         sum(downloads) FILTER (WHERE cast(substr(day,9) AS INTEGER)<=k) AS early,
         avg(downloads) FILTER (WHERE cast(substr(day,9) AS INTEGER)>k) AS rest_avg
  FROM daily CROSS JOIN cut
  GROUP BY tool,substr(day,1,7),k
),
pair AS (
  SELECT c.tool, c.month, c.k,
         p.early AS early_prev, c.early AS early_now,
         c.early-p.early AS early_change,
         m.total-q.total AS total_change,
         p.rest_avg AS rest_prev, c.rest_avg AS rest_now
  FROM parts c
  JOIN parts p ON p.tool=c.tool AND p.k=c.k
    AND p.month=strftime('%Y-%m',c.month||'-01','-1 month')
  JOIN monthly m ON (m.tool,m.month)=(c.tool,c.month)
  JOIN monthly q ON (q.tool,q.month)=(p.tool,p.month)
)
SELECT *, total_change-early_change AS rest_change,
       early_change*1.0/nullif(total_change,0) AS early_fraction,
       rest_now/nullif(rest_prev,0)-1 AS rest_growth
FROM pair ORDER BY tool,month,k;
