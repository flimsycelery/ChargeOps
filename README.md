# ChargeOps

An EV charger can look online while drivers still fail to charge. ChargeOps records what chargers report over OCPP 1.6J and judges each charging session from that evidence.

**Status:** early development, tested on simulated data only.

## What works
- Handles `BootNotification`, `Heartbeat`, `StatusNotification`, `StartTransaction`, `MeterValues` and `StopTransaction`
- Stores charger messages and energy readings in PostgreSQL
- A resent `StartTransaction` does not create a second session
- Classifies sessions as `successful`, `failed` or `unknown`
- Simulates faults, lost messages and five chargers running at once
- Reports success rate with data coverage, so unknown sessions do not distort a charger's score
- Flags chargers with fewer than 30 known outcomes as `insufficient_data`

| Outcome | When |
|---|---|
| unknown | Start or Stop was never received, charger went silent for 48 hours, meter reading is invalid, or stop reason is unclear |
| failed | Connector fault, under 0.1 kWh delivered, emergency stop, power loss or hard reset |
| successful | Normal stop with none of the above |

A missing Stop is detected when the connector reports `Available` again.

**Success rate** = successful / (successful + failed). **Coverage** = sessions with a known outcome / all closed sessions.

## Run it (Windows PowerShell)
Needs Python 3.11 and Docker Desktop.

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Set-Content .env "POSTGRES_PASSWORD=choosepassword123"
docker compose up -d
```

Wait a few seconds, then set up the database (first time only):

```
docker compose cp backend/schema.sql db:/tmp/schema.sql
docker compose exec db psql -U chargeops -f /tmp/schema.sql
docker compose cp backend/seed.sql db:/tmp/seed.sql
docker compose exec db psql -U chargeops -f /tmp/seed.sql
docker compose cp backend/reliability.sql db:/tmp/reliability.sql
docker compose exec db psql -U chargeops -f /tmp/reliability.sql
```

Start the server with `python backend\server.py`. In a second terminal, activate `.venv` and run one scenario or all five chargers:

```
python simulator\charger.py normal
python simulator\fleet.py
```

Scenarios: `normal`, `low_energy`, `fault`, `emergency`, `missing_start`, `missing_stop`.

View the metrics:

```
docker compose exec db psql -U chargeops -c "SELECT * FROM charger_reliability;"
```

## MCP server
Lets an AI assistant answer questions about charger reliability using data from the database, through three read-only tools.

### Tools
- `get_reliability`: outcome counts, success rate, coverage and data status for each charger
- `get_recent_sessions`: the latest sessions for one charger (10 by default, 50 at most)
- `get_session`: full details of one session, by ID

### Connect to Claude Desktop
Start the database with `docker compose up -d`. Add this to `claude_desktop_config.json`, using your own paths, then quit and reopen Claude Desktop.

```json
{
  "mcpServers": {
    "chargeops": {
      "command": "C:\\path\\to\\chargeops\\.venv\\Scripts\\python.exe",
      "args": ["C:\\path\\to\\chargeops\\mcp_server\\chargeops_mcp.py"]
    }
  }
}
```

If the file already has settings, add only the `mcpServers` entry.

## Tests

docker compose exec db createdb -U chargeops chargeops_test
docker compose exec db psql -U chargeops -d chargeops_test -f /tmp/schema.sql
docker compose exec db psql -U chargeops -d chargeops_test -f /tmp/seed.sql
docker compose exec db psql -U chargeops -d chargeops_test -f /tmp/reliability.sql

Stop the server first (the tests start their own), then run:

```
python -m pytest
```

14 tests cover outcome rules, the six scenarios, meter readings, the silent-charger timeout, concurrent chargers and the MCP tools. Duplicate handling has only been checked manually.

## Limitations
- Not validated on real chargers
- Simulated chargers use one connector each
- Tests write to the development database, so test sessions appear in the metrics
- No authentication
