import asyncio
import sys

sys.path.append("mcp_server")

from mcp import Client
from chargeops_mcp import mcp


def test_mcp_tools():
    async def run():
        async with Client(mcp) as client:
            tools = await client.list_tools()
            assert sorted(t.name for t in tools.tools) == [
                "get_recent_sessions", "get_reliability", "get_session"]

            result = await client.call_tool("get_reliability", {})
            assert not result.is_error
            for row in result.structured_content["result"]:
                known = row["successful"] + row["failed"]
                expected = "insufficient_data" if known < 30 else "enough_data"
                assert row["data_status"] == expected
            print(result.structured_content)

    asyncio.run(run())