-- Subtract row offsets to identify consecutive labels, even when rows are absent.
CREATE TEMP TABLE episodes AS
WITH tagged AS (
 SELECT *, t - row_number() OVER (PARTITION BY site,season,pm ORDER BY t)
                    * INTERVAL '15 minutes' AS segment
 FROM readings WHERE pm IS NOT NULL AND season <> 'baseline'
)
SELECT city,site,label,season,pm,min(t) first_label,max(t) last_label,count(*) AS n_quarters,
       count(DISTINCT pm10) pm10_values, count(DISTINCT no2) no2_values,
       count(DISTINCT temperature) temperature_values, count(DISTINCT humidity) humidity_values
FROM tagged GROUP BY city,site,label,season,pm,segment HAVING count(*)>=12;
