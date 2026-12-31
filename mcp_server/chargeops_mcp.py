import os
from pathlib import Path

import asyncpg
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

load_dotenv(Path(__file__).parent.parent / ".env")
mcp = MCPServer("chargeops")


async def fetch(sql, *args):
    conn = await asyncpg.connect(
        host="127.0.0.1", user="chargeops", database=os.getenv("DB_NAME", "chargeops"),
        password=os.environ["POSTGRES_PASSWORD"],
        server_settings={"default_transaction_read_only": "on"})
    try:
        return [dict(row) for row in await conn.fetch(sql, *args)]
    finally:
        await conn.close()


@mcp.tool()
@mcp.tool()
async def get_reliability() -> list[dict]:
    """Success rate and data coverage (percentages) for each charger.
    Do not rank chargers marked insufficient_data."""
    return await fetch(
        "SELECT charger_id, successful, failed, unknown, "
        "success_rate::float, coverage::float, data_status "
        "FROM charger_reliability ORDER BY charger_id")

@mcp.tool()
async def get_recent_sessions(charger_id: str, limit: int = 10) -> list[dict]:
    """Latest charging sessions for one charger, newest first."""
    return await fetch(
        "SELECT id, started_at::text, stopped_at::text, outcome, outcome_reason "
        "FROM charging_sessions WHERE charger_id = $1 ORDER BY id DESC LIMIT $2",
        charger_id, max(1, min(limit, 50)))


@mcp.tool()
async def get_session(session_id: int) -> dict:
    """Full details of one charging session."""
    rows = await fetch(
        "SELECT id, charger_id, connector_no, started_at::text, stopped_at::text, "
        "meter_start_wh, meter_stop_wh, stop_reason, outcome, outcome_reason "
        "FROM charging_sessions WHERE id = $1", session_id)
    return rows[0] if rows else {"error": "session not found"}


if __name__ == "__main__":
    mcp.run()