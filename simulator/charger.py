import asyncio

from ocpp.v16 import ChargePoint, call
from websockets.asyncio.client import connect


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
        listener.cancel()


asyncio.run(main())