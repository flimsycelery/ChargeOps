INSERT INTO stations (name) VALUES ('Station 1') ON CONFLICT DO NOTHING;
INSERT INTO chargers (id, station_id)
SELECT 'CP001', id FROM stations WHERE name = 'Station 1'
ON CONFLICT DO NOTHING;

INSERT INTO chargers (id, station_id)
SELECT charger_id, s.id
FROM stations s, unnest(ARRAY['CP002','CP003','CP004','CP005']) AS charger_id
WHERE s.name = 'Station 1'
ON CONFLICT DO NOTHING;