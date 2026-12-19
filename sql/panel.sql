SELECT "Station ID", "Station Name", "Timestamp", "PM2.5 (µg/m³)"
FROM source
WHERE lower(trim("State")) = 'delhi' AND lower(trim("City")) = 'delhi'
  AND "Timestamp" >= ? AND "Timestamp" < ?
ORDER BY "Station ID", "Timestamp", "Station Name", "PM2.5 (µg/m³)"
