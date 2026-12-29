import asyncio

from charger import main

PLAN = {"CP001": "normal", "CP002": "low_energy", "CP003": "fault",
        "CP004": "emergency", "CP005": "missing_stop"}


async def run_fleet():
    await asyncio.gather(*(main(story, cid) for cid, story in PLAN.items()))


asyncio.run(run_fleet())