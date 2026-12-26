import asyncio

from ocpp.v16 import ChargePoint, call
from websockets.asyncio.client import connect
from datetime import datetime, timezone


async def main():
    url = "ws://localhost:9000/CP001"
    async with connect(url, subprotocols=["ocpp1.6"]) as websocket:
        charger = ChargePoint("CP001", websocket)
        listener = asyncio.create_task(charger.start())  # reads replies

        reply = await charger.call(call.BootNotification(
            charge_point_vendor="DemoVendor",
            charge_point_model="DemoModel",
        ))
        print("Server replied:", reply.status)
        
        beat = await charger.call(call.Heartbeat())   # send, wait for reply
        print("Server time:", beat.current_time)      # show the time in it

        await charger.call(call.StatusNotification(
            connector_id=1, error_code="NoError", status="Available",
            timestamp=datetime.now(timezone.utc).isoformat(),
        ))

        start = call.StartTransaction(
            connector_id=1, id_tag="TAG001", meter_start=100000,  # in Wh
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        first = await charger.call(start)
        second = await charger.call(start)
        print("Transaction IDs:", first.transaction_id, second.transaction_id)

        await charger.call(call.StopTransaction(
            transaction_id=first.transaction_id, meter_stop=120000,
            timestamp=datetime.now(timezone.utc).isoformat(), reason="Local",
        ))

        listener.cancel()


asyncio.run(main())