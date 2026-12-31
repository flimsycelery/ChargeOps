CREATE OR REPLACE VIEW charger_reliability AS
SELECT
    charger_id,
    COUNT(*) FILTER (WHERE outcome = 'successful') AS successful,
    COUNT(*) FILTER (WHERE outcome = 'failed')     AS failed,
    COUNT(*) FILTER (WHERE outcome = 'unknown')    AS unknown,
    ROUND(100.0 * COUNT(*) FILTER (WHERE outcome = 'successful')
          / NULLIF(COUNT(*) FILTER (WHERE outcome IN ('successful','failed')), 0), 1)
          AS success_rate,
    ROUND(100.0 * COUNT(*) FILTER (WHERE outcome IN ('successful','failed'))
          / NULLIF(COUNT(*) FILTER (WHERE outcome IS NOT NULL), 0), 1)
          AS coverage,
    CASE WHEN COUNT(*) FILTER (WHERE outcome IN ('successful','failed')) < 30
         THEN 'insufficient_data' ELSE 'enough_data' END AS data_status
FROM charging_sessions
GROUP BY charger_id;