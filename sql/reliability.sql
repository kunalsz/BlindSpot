-- Local label time throughout. Fail closed on invalid keys in the pinned release.
SET TimeZone='Asia/Kolkata';
CREATE TEMP TABLE raw AS
SELECT "City" city, "Station ID" site, "Station Name" label,
       "Timestamp"::TIMESTAMP t, date_trunc('hour', t) h,
       CASE WHEN month(t)<4 THEN 'baseline' WHEN month(t)<6 THEN 'summer'
            ELSE 'winter' END season,
       CASE WHEN isfinite("PM2.5 (µg/m³)") AND "PM2.5 (µg/m³)" >= 0
            THEN "PM2.5 (µg/m³)" END pm,
       "PM10 (µg/m³)" pm10, "NO2 (µg/m³)" no2, "AT (°C)" temperature, "RH (%)" humidity
FROM source
WHERE "City" IN ('Delhi','Mumbai','Bengaluru','Hyderabad','Kolkata','Lucknow')
  AND year(t)=2025 AND month(t) IN (2,3,4,5,11,12);
SELECT CASE WHEN count(*) <> count(DISTINCT (site,t)) OR
    count(*) FILTER (WHERE epoch(t)%900<>0 OR site IS NULL)>0
    OR count(DISTINCT site)<>count(DISTINCT (city,site,label))
    THEN error('Unexpected station identity, duplicate or off-grid key') END FROM raw;

CREATE TEMP TABLE cohort AS
SELECT city,site,label FROM raw GROUP BY ALL
HAVING count(DISTINCT h) FILTER (WHERE season='summer') >= 0.9*1464
   AND count(DISTINCT h) FILTER (WHERE season='winter') >= 0.9*1464;
CREATE TEMP TABLE readings AS SELECT r.* FROM raw r SEMI JOIN cohort USING(site);
CREATE TEMP TABLE hourly AS
SELECT site, city, season, h, count(pm) n,avg(pm) available_pm,
       CASE WHEN n=4 THEN round(avg(pm),6) END strict_pm,
       CASE WHEN n>=3 THEN round(avg(pm),6) END relaxed_pm
FROM readings GROUP BY site,city,season,h;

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

-- Edges are learned only from February and March, never from test periods.
CREATE TEMP TABLE pairs AS
SELECT a.city,a.season,a.h,a.site s1,b.site s2,a.strict_pm x,b.strict_pm y,
       ln(1+a.strict_pm)-ln(1+b.strict_pm) ratio
FROM hourly a JOIN hourly b ON a.city=b.city AND a.h=b.h AND a.site<b.site
WHERE a.strict_pm IS NOT NULL AND b.strict_pm IS NOT NULL;
CREATE TEMP TABLE edges AS
WITH fit AS (
 SELECT city,s1,s2,count(*) support,corr(x,y) rho,median(ratio) center
 FROM pairs WHERE season='baseline' GROUP BY ALL
 HAVING support>=700 AND isfinite(rho) AND rho>=0.8
)
SELECT f.*,quantile_cont(abs(ratio-center),0.99) cutoff
FROM fit f JOIN pairs USING(city,s1,s2) WHERE season='baseline' GROUP BY ALL;
CREATE TEMP TABLE scores AS
SELECT p.*,abs(ratio-center) residual,cutoff,rho
FROM pairs p JOIN edges USING(city,s1,s2) WHERE season<>'baseline';
CREATE TEMP TABLE unusual AS SELECT * FROM scores WHERE residual>cutoff;

-- Dense comparison grid includes absent station-hours. Exclude target from proxy.
CREATE TEMP TABLE exposure AS
WITH grid AS (
 SELECT site,city,season,h FROM cohort CROSS JOIN
 (VALUES ('summer',TIMESTAMP '2025-04-01'),('winter',TIMESTAMP '2025-11-01')) d(season,start_h)
 CROSS JOIN LATERAL generate_series(start_h,start_h+INTERVAL '1463 hours',INTERVAL '1 hour') g(h)
), proxy AS (
 SELECT grid.*,coalesce(n,0) populated,
    median(available_pm) OVER peers AS peer_pm, count(available_pm) OVER peers AS peer_n
 FROM grid LEFT JOIN hourly USING(site,city,season,h)
 WINDOW peers AS (PARTITION BY city,h ROWS BETWEEN UNBOUNDED PRECEDING
                   AND UNBOUNDED FOLLOWING EXCLUDE CURRENT ROW)
)
SELECT *,quantile_cont(peer_pm,0.8) OVER (PARTITION BY city,season) threshold
FROM proxy;
