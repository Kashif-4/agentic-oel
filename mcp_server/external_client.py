import os
import sys
import asyncio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def run_external_client():
    # Force UTF-8 for Windows terminal to support emojis from wttr.in
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding='utf-8')
        
    # 1. Connection Establishment
    python_path = os.path.join("d:\\PastPapers\\agentic-past-paper\\backend\\venv\\Scripts\\python.exe")
    server_script = os.path.join("d:\\PastPapers\\agentic-past-paper\\mcp_server\\external_server.py")
    
    server_params = StdioServerParameters(
        command=python_path,
        args=[server_script],
        env=os.environ.copy()
    )

    print("=== External MCP Pipeline Demo ===")
    print("Connecting to ExternalWeatherService MCP Server...")

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print("[OK] Connection Established.")

            # 2. Tool Discovery
            print("\n--- Requirement: Tool Discovery ---")
            tools = await session.list_tools()
            for tool in tools.tools:
                print(f"Discovered Tool: [{tool.name}]")
                print(f"  Description: {tool.description}")
            
            # 3. Context Passing & Tool Invocation
            print("\n--- Requirement: Context Passing & Invocation ---")
            # Passing the context "London" to the external tool
            context_location = "London"
            print(f"Passing Context: location = '{context_location}'")
            print(f"Invoking External API Tool: get_current_weather...")
            
            try:
                response = await session.call_tool("get_current_weather", {"location": context_location})
                
                # 4. Response Handling
                print("\n--- Requirement: Structured Response Handling ---")
                print(f"Raw Object Captured: {type(response.content[0])}")
                print("\nFINAL EXTERNAL DATA RECEIVED:")
                print(response.content[0].text)
                
            except Exception as e:
                print(f"\n[X] Tool Invocation Failed: {str(e)}")
            
            print("\n=== Demo Complete ===")

if __name__ == "__main__":
    asyncio.run(run_external_client())
