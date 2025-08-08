import asyncio
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client
 
async def main():
    async with streamablehttp_client("https://sales-api-mcp-server-test-vww9j7.5sc6y6-1.usa-e2.cloudhub.io/mcp") as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()  # No arguments
 
            tools_response = await session.list_tools()
            print("Tools:", tools_response)
 
            result = await session.call_tool(
                name="sales-api-select-objects",
                arguments={
                    "identifier": "OPPORTUNITIES_WON",
                    "fields": "CloseDate,StageName,Name,Account_Name,Owner_Name",
                    "object": "Opportunity",
                    "filter": "StageName = 'Closed Won'",
                },
            )
            print("Result:", result)
 
if __name__ == "__main__":
    asyncio.run(main())