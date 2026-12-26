# ChargeOps Intelligence

An EV charger can look online while drivers still fail to charge. ChargeOps records what chargers report over OCPP 1.6J and judges each charging session from that evidence.

**Status:** early development, tested on simulated data only.

## What works
- Handles `BootNotification`, `Heartbeat`, `StatusNotification`, `StartTransaction` and `StopTransaction`
- Stores incoming charger messages in PostgreSQL
- A resent `StartTransaction` does not create a second session
- Classifies stopped sessions as `successful`, `failed` or `unknown`

| Outcome | When |
|---|---|
| unknown | Start was never received, meter reading is invalid, or stop reason is unclear |
| failed | Connector fault, under 0.1 kWh delivered, emergency stop, power loss or hard reset |
| successful | Normal stop with none of the above |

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

Start the server with `python backend\server.py`. In a second terminal, activate `.venv` and run `python simulator\charger.py`.

## Tests
```
python -m pytest
```
Covers three outcome rules. Duplicate handling has only been checked manually.

## Limitations
- Not validated on real chargers
- A session with no `StopTransaction` stays open
- One simulated charger, no injected faults yet
- No authentication