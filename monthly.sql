WITH ordered AS (
    SELECT *,
           substr(day, 1, 7) AS month,
           row_number() OVER w AS pos,
           count(*) OVER (PARTITION BY tool, substr(day, 1, 7)) AS n
    FROM daily
    WINDOW w AS (PARTITION BY tool, substr(day, 1, 7) ORDER BY downloads, day)
),
monthly AS (
    SELECT tool,
           month,
           sum(downloads) AS total,
           avg(CASE WHEN pos IN ((n + 1) / 2, (n + 2) / 2) THEN downloads END) AS typical,
           sum(CASE WHEN substr(day, 9, 2) <= '06' THEN downloads ELSE 0 END) * 1.0 / NULLIF(sum(downloads), 0) AS first6
    FROM ordered
    GROUP BY tool, month
),
ranked AS (
    SELECT *,
           dense_rank() OVER (PARTITION BY month ORDER BY total DESC) AS ranking
    FROM monthly
)
SELECT cur.tool,
       cur.month,
       cur.total,
       cur.typical,
       cur.first6,
       cur.ranking,
       cur.total * 1.0 / NULLIF(prev.total, 0) - 1.0 AS growth,
       cur.typical * 1.0 / NULLIF(prev.typical, 0) - 1.0 AS shift
FROM ranked cur
LEFT JOIN ranked prev
  ON prev.tool = cur.tool
 AND prev.month = strftime('%Y-%m', cur.month || '-01', '-1 month')
ORDER BY cur.tool, cur.month;
