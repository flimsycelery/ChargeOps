import hashlib
import json
import os
from datetime import datetime, timedelta

import asyncpg
from dotenv import load_dotenv
from outcomes import classify

load_dotenv()  # reads .env
pool = None


async def connect_db():
    global pool
    pool = await asyncpg.create_pool(
        host="127.0.0.1", user="chargeops", database=os.getenv("DB_NAME", "chargeops"),
        password=os.environ["POSTGRES_PASSWORD"],
    )


async def save_event(charger_id, raw):
    await pool.execute(
    "UPDATE chargers SET last_seen_at = now() WHERE id = $1", charger_id)
    message = json.loads(raw)
    if message[0] != 2:  # 2 = a request from the charger
        return
    _, message_id, action, payload = message

    body = json.dumps(payload, sort_keys=True)
    dedup_key = hashlib.sha256(f"{charger_id}|{action}|{body}".encode()).hexdigest()

    if action == "MeterValues":
        ts = payload["meterValue"][0]["timestamp"]
    else:
        ts = payload.get("timestamp")

    original = None
    if ts:  # without a timestamp we can't tell a resend from a new message
        original = await pool.fetchval(
            "SELECT id FROM charger_events "
            "WHERE dedup_key = $1 AND duplicate_of IS NULL LIMIT 1",
            dedup_key,
        )

    await pool.execute(
        "INSERT INTO charger_events (charger_id, message_id, action, payload, "
        "dedup_key, duplicate_of, charger_time) "
        "VALUES ($1, $2, $3, $4::jsonb, $5, $6, $7)",
        charger_id, message_id, action, body, dedup_key, original,
        datetime.fromisoformat(ts) if ts else None,
    )

async def set_connector_status(charger_id, connector_no, status):
    # insert the connector, or update it if it already exists
    await pool.execute(
        "INSERT INTO connectors (charger_id, connector_no, status) "
        "VALUES ($1, $2, $3) "
        "ON CONFLICT (charger_id, connector_no) DO UPDATE SET status = $3",
        charger_id, connector_no, status,
    )

async def start_session(charger_id, connector_no, id_tag, meter_start, timestamp):
    started_at = datetime.fromisoformat(timestamp)

    # have we already created this session? (a resent message)
    existing = await pool.fetchval(
        "SELECT id FROM charging_sessions WHERE charger_id = $1 "
        "AND connector_no = $2 AND id_tag = $3 AND meter_start_wh = $4 "
        "AND started_at = $5",
        charger_id, connector_no, id_tag, meter_start, started_at,
    )
    if existing:
        return existing

    # new session: the database generates the ID
    return await pool.fetchval(
        "INSERT INTO charging_sessions "
        "(charger_id, connector_no, id_tag, meter_start_wh, started_at) "
        "VALUES ($1, $2, $3, $4, $5) RETURNING id",
        charger_id, connector_no, id_tag, meter_start, started_at,
    )

async def stop_session(charger_id, tx_id, meter_stop, timestamp, reason):
    stopped_at = datetime.fromisoformat(timestamp)
    session = await pool.fetchrow(
        "SELECT * FROM charging_sessions WHERE id = $1 AND charger_id = $2",
        tx_id, charger_id)

    if session is None:  # we never got the Start
        await pool.execute(
            "INSERT INTO charging_sessions (charger_id, reported_tx_id, "
            "stopped_at, meter_stop_wh, stop_reason, outcome, outcome_reason) "
            "SELECT $1::text, $2::int, $3::timestamptz, $4::int, $5::text, "
            "'unknown', 'missing_start' WHERE NOT EXISTS (SELECT 1 FROM "
            "charging_sessions WHERE charger_id = $1 AND reported_tx_id = $2 "
            "AND stopped_at = $3)",
            charger_id, tx_id, stopped_at, meter_stop, reason)
        return

    had_fault = await pool.fetchval(
        "SELECT EXISTS (SELECT 1 FROM charger_events WHERE charger_id = $1 "
        "AND action = 'StatusNotification' AND payload->>'status' = 'Faulted' "
        "AND (payload->>'connectorId')::int = $2 "
        "AND COALESCE(charger_time, received_at) BETWEEN $3 AND $4)",
        charger_id, session["connector_no"], session["started_at"], stopped_at)

    outcome, why = classify(session["meter_start_wh"], meter_stop, reason, had_fault)
    await pool.execute(
        "UPDATE charging_sessions SET stopped_at = $2, meter_stop_wh = $3, "
        "stop_reason = $4, outcome = $5, outcome_reason = $6 WHERE id = $1",
        tx_id, stopped_at, meter_stop, reason, outcome, why)

async def close_abandoned(charger_id, connector_no, free_at):
    await pool.execute(
        "UPDATE charging_sessions SET outcome = 'unknown', "
        "outcome_reason = 'missing_stop' "
        "WHERE charger_id = $1 AND connector_no = $2 "
        "AND outcome IS NULL AND started_at < $3",
        charger_id, connector_no, datetime.fromisoformat(free_at))

async def save_meter_values(charger_id, tx_id, meter_value):
    for reading in meter_value:
        measured_at = datetime.fromisoformat(reading["timestamp"])
        for sample in reading["sampled_value"]:
            # only keep energy readings (the default type in OCPP)
            kind = sample.get("measurand", "Energy.Active.Import.Register")
            if kind != "Energy.Active.Import.Register":
                continue
            wh = float(sample["value"])
            if sample.get("unit") == "kWh":
                wh *= 1000

            # store it if the session is this charger's and it's not a resend
            await pool.execute(
                "INSERT INTO meter_values (session_id, measured_at, energy_wh) "
                "SELECT id, $3::timestamptz, $4::numeric FROM charging_sessions "
                "WHERE id = $1 AND charger_id = $2 AND NOT EXISTS ("
                "SELECT 1 FROM meter_values "
                "WHERE session_id = $1 AND measured_at = $3)",
                tx_id, charger_id, measured_at, wh)

async def close_silent(current_time, hours=48):
    await pool.execute(
        "UPDATE charging_sessions s SET outcome = 'unknown', "
        "outcome_reason = 'charger_silent' FROM chargers c "
        "WHERE s.charger_id = c.id AND s.outcome IS NULL "
        "AND c.last_seen_at < $1",
        current_time - timedelta(hours=hours))

