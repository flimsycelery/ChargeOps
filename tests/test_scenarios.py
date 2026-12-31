import asyncio
import os
import socket
import subprocess
import sys
import time

import asyncpg
import pytest
from dotenv import load_dotenv

from datetime import datetime, timezone

sys.path.append("backend")
import storage

load_dotenv()


def port_open():
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", 9000)) == 0


def query(sql, *args):
    async def run():
        conn = await asyncpg.connect(
            host="127.0.0.1", user="chargeops", database=os.getenv("DB_NAME", "chargeops"),
            password=os.environ["POSTGRES_PASSWORD"])
        rows = await conn.fetch(sql, *args)
        await conn.close()
        return rows
    return asyncio.run(run())


@pytest.fixture(scope="module")
def server():
    # start the server before these tests, stop it afterwards
    assert not port_open(), "Stop your running server first"
    process = subprocess.Popen(
        [sys.executable, "backend/server.py"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):  # wait up to 5 seconds
        if port_open():
            break
        time.sleep(0.1)
    yield
    process.terminate()
    process.wait()


@pytest.mark.parametrize("scenario, outcome, reason", [
    ("normal", "successful", "Local"),
    ("low_energy", "failed", "low_energy"),
    ("fault", "failed", "fault"),
    ("emergency", "failed", "EmergencyStop"),
    ("missing_start", "unknown", "missing_start"),
    ("missing_stop", "unknown", "missing_stop"),
])
def test_scenario(server, scenario, outcome, reason):
    last_id = query("SELECT COALESCE(MAX(id), 0) FROM charging_sessions")[0][0]

    subprocess.run([sys.executable, "simulator/charger.py", scenario],
                   check=True, timeout=30)

    rows = query("SELECT outcome, outcome_reason FROM charging_sessions "
                 "WHERE id > $1", last_id)
    assert [tuple(r) for r in rows] == [(outcome, reason)]

def test_meter_reading_is_stored(server):
    subprocess.run([sys.executable, "simulator/charger.py", "normal"],
                   check=True, timeout=30)
    rows = query("SELECT energy_wh FROM meter_values WHERE session_id = "
                 "(SELECT MAX(id) FROM charging_sessions)")
    assert [r["energy_wh"] for r in rows] == [110000]

@pytest.mark.parametrize("hours_silent, expected", [(49, "unknown"), (1, None)])
def test_silent_charger(hours_silent, expected):
    charger = f"TEST-{hours_silent}H"
    query("INSERT INTO chargers (id, station_id, last_seen_at) "
          "SELECT $1::text, id, now() - make_interval(hours => $2) "
          "FROM stations LIMIT 1 "
          "ON CONFLICT (id) DO UPDATE SET last_seen_at = EXCLUDED.last_seen_at",
          charger, hours_silent)
    session_id = query(
        "INSERT INTO charging_sessions (charger_id, connector_no, started_at) "
        "VALUES ($1, 1, now() - interval '50 hours') RETURNING id", charger)[0][0]

    async def run_check():
        await storage.connect_db()
        await storage.close_silent(datetime.now(timezone.utc))
        await storage.pool.close()

    asyncio.run(run_check())

    rows = query("SELECT outcome FROM charging_sessions WHERE id = $1", session_id)
    assert rows[0]["outcome"] == expected

def test_fleet_runs_at_once(server):
    last_id = query("SELECT COALESCE(MAX(id), 0) FROM charging_sessions")[0][0]
    subprocess.run([sys.executable, "simulator/fleet.py"], check=True, timeout=30)
    rows = query("SELECT charger_id, outcome FROM charging_sessions "
                 "WHERE id > $1 ORDER BY charger_id", last_id)
    assert [tuple(r) for r in rows] == [
        ("CP001", "successful"), ("CP002", "failed"), ("CP003", "failed"),
        ("CP004", "failed"), ("CP005", "unknown")]