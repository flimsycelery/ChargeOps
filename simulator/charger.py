import asyncio
import sys
from datetime import datetime, timezone

from ocpp.v16 import ChargePoint, call
from websockets.asyncio.client import connect

# name: (energy in Wh, stop reason, has fault, sends start, expected outcome)
SCENARIOS = {
    "normal":        (20000, "Local",         False, True,  "successful"),
    "low_energy":    (50,    "Local",         False, True,  "failed"),
    "fault":         (5000,  "Other",         True,  True,  "failed"),
    "emergency":     (5000,  "EmergencyStop", False, True,  "failed"),
    "missing_start": (20000, "Local",         False, False, "unknown"),
    "missing_stop":  (0,     "Local",         False, True,  "unknown"),
}


def now():
    return datetime.now(timezone.utc).isoformat()


async def send_status(charger, status, error="NoError"):
    await charger.call(call.StatusNotification(
        connector_id=1, error_code=error, status=status, timestamp=now()))


async def main(name, charger_id="CP001"):
    energy, reason, has_fault, sends_start, expected = SCENARIOS[name]
    url = f"ws://localhost:9000/{charger_id}"

    async with connect(url, subprotocols=["ocpp1.6"]) as websocket:
        charger = ChargePoint(charger_id, websocket)
        listener = asyncio.create_task(charger.start())
        await charger.call(call.BootNotification(
            charge_point_vendor="DemoVendor", charge_point_model="DemoModel"))

        transaction_id = 9999  # used when we "lose" the start
        if sends_start:
            reply = await charger.call(call.StartTransaction(
                connector_id=1, id_tag="TAG001",
                meter_start=100000, timestamp=now()))
            transaction_id = reply.transaction_id
            await charger.call(call.MeterValues(
                connector_id=1, transaction_id=transaction_id,
                meter_value=[{"timestamp": now(), "sampled_value": [
                    {"value": str(100000 + energy // 2), "unit": "Wh"}]}]))

        if has_fault:
            await send_status(charger, "Faulted", "OtherError")

        if name != "missing_stop":
            await charger.call(call.StopTransaction(
                transaction_id=transaction_id, meter_stop=100000 + energy,
                timestamp=now(), reason=reason))
        await send_status(charger, "Available")

        print(f"{charger_id} {name}: expected {expected} (transaction {transaction_id})")
        listener.cancel()


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))