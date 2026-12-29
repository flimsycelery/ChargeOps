import asyncio
from datetime import datetime, timezone

from ocpp.routing import on
from ocpp.v16 import ChargePoint, call_result
from websockets.asyncio.server import serve
from storage import connect_db, save_event, set_connector_status,start_session,stop_session,close_abandoned,save_meter_values,close_silent


class Charger(ChargePoint):
    # runs when a BootNotification arrives
    @on("BootNotification")
    def on_boot(self, charge_point_vendor, charge_point_model, **kwargs):
        print(f"{self.id} booted: {charge_point_vendor} {charge_point_model}")
        return call_result.BootNotification(
            current_time=datetime.now(timezone.utc).isoformat(),
            interval=30,  # seconds between heartbeats
            status="Accepted",
        )

    # runs when a Heartbeat arrives
    @on("Heartbeat")
    def on_heartbeat(self):
        print(f"{self.id} heartbeat")
        return call_result.Heartbeat(
            current_time=datetime.now(timezone.utc).isoformat(),
        )
    @on("StatusNotification")
    async def on_status(self, connector_id, error_code, status, **kwargs):
        await set_connector_status(self.id, connector_id, status)
        if status == "Available" and kwargs.get("timestamp"):
            await close_abandoned(self.id, connector_id, kwargs["timestamp"])
        return call_result.StatusNotification()

    async def route_message(self, raw_msg):
        await save_event(self.id, raw_msg)  # save first
        await super().route_message(raw_msg)  # then handle

    @on("StartTransaction")
    async def on_start(self, connector_id, id_tag, meter_start, timestamp, **kwargs):
        session_id = await start_session(
            self.id, connector_id, id_tag, meter_start, timestamp)
        return call_result.StartTransaction(
            transaction_id=session_id,
            id_tag_info={"status": "Accepted"},
        )
    @on("StopTransaction")
    async def on_stop(self, transaction_id, meter_stop, timestamp,
                      reason="Local", **kwargs):
        await stop_session(self.id, transaction_id, meter_stop, timestamp, reason)
        return call_result.StopTransaction()
    @on("MeterValues")
    async def on_meter(self, connector_id, meter_value, transaction_id=None, **kwargs):
        await save_meter_values(self.id, transaction_id, meter_value)
        return call_result.MeterValues()


async def on_connect(websocket):
    charger_id = websocket.request.path.strip("/")  # ID comes from the URL
    await Charger(charger_id, websocket).start()

async def check_silent_chargers():
    while True:
        await close_silent(datetime.now(timezone.utc))
        await asyncio.sleep(60)  # check every minute

async def main():
    await connect_db()
    async with serve(on_connect, "localhost", 9000, subprotocols=["ocpp1.6"]):
        print("Server listening on port 9000")
        await asyncio.Future()  # run forever


asyncio.run(main())