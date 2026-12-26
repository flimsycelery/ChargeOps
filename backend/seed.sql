INSERT INTO stations (name) VALUES ('Station 1') ON CONFLICT DO NOTHING;
INSERT INTO chargers (id, station_id)
SELECT 'CP001', id FROM stations WHERE name = 'Station 1'
ON CONFLICT DO NOTHING;