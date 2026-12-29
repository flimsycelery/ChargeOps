# ChargeOps

An EV charger can look online while drivers still fail to charge. ChargeOps records what chargers report over OCPP 1.6J and judges each charging session from that evidence.

**Status:** early development, tested on simulated data only.

## What works
- Handles `BootNotification`, `Heartbeat`, `StatusNotification`, `StartTransaction` and `StopTransaction`
- Stores incoming charger messages in PostgreSQL
- A resent `StartTransaction` does not create a second session
- Classifies sessions as `successful`, `failed` or `unknown`
- A silent charger's sessions are marked unknown after 48 hours
- Simulates charging faults and lost messages

| Outcome | When |
|---|---|
| unknown | Start or Stop was never received, meter reading is invalid, or stop reason is unclear |
| failed | Connector fault, under 0.1 kWh delivered, emergency stop, power loss or hard reset |
| successful | Normal stop with none of the above |

A missing Stop is detected when the connector reports `Available` again.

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
```

Start the server with `python backend\server.py`. In a second terminal, activate `.venv` and run a scenario:

```
python simulator\charger.py normal
```

Scenarios: `normal`, `low_energy`, `fault`, `emergency`, `missing_start`, `missing_stop`.

## Tests
```
python -m pytest
```
Covers three outcome rules. Scenarios and duplicate handling are checked manually.

## Limitations
- Not validated on real chargers
- If a charger goes silent, its session stays open (no timeout yet)
- One simulated charger, one scenario at a time
- No authentication
