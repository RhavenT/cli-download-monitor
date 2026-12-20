WITH ordered AS (
 SELECT *, substr(day,1,7) AS month,
 row_number() OVER w AS pos, count(*) OVER (PARTITION BY tool,substr(day,1,7)) AS n
 FROM daily WINDOW w AS (PARTITION BY tool,substr(day,1,7) ORDER BY downloads,day)
), monthly AS (
 SELECT tool,month,sum(downloads) AS total,
 avg(CASE WHEN pos IN ((n+1)/2,(n+2)/2) THEN downloads END) AS typical,
 sum(CASE WHEN substr(day,9,2)<='06' THEN downloads ELSE 0 END)*1.0/sum(downloads) AS first6
 FROM ordered GROUP BY tool,month
)
SELECT *,dense_rank() OVER (PARTITION BY month ORDER BY total DESC) AS ranking,
 total*1.0/lag(total) OVER w-1 AS growth,typical/lag(typical) OVER w-1 AS shift
FROM monthly WINDOW w AS (PARTITION BY tool ORDER BY month)
ORDER BY tool,month;
