import hashlib
import json
import os
from datetime import datetime

import asyncpg
from dotenv import load_dotenv

load_dotenv()  # reads .env
pool = None


async def connect_db():
    global pool
    pool = await asyncpg.create_pool(
        host="127.0.0.1", user="chargeops", database="chargeops",
        password=os.environ["POSTGRES_PASSWORD"],
    )


async def save_event(charger_id, raw):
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