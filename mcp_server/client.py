import os
import sys
import asyncio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Standalone MCP Client for Part B
async def run_client():
    # 1. Server configuration
    # Use the same venv as Part A for consistency
    python_path = os.path.join("d:\\PastPapers\\agentic-past-paper\\backend\\venv\\Scripts\\python.exe")
    server_script = os.path.join("d:\\PastPapers\\agentic-past-paper\\mcp_server\\server.py")
    
    server_params = StdioServerParameters(
        command=python_path,
        args=[server_script],
        env=os.environ.copy()
    )

    print("--- MCP Client Initialized ---")
    print(f"Connecting to server: {server_script}")

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            # Initialize
            await session.initialize()
            print("\n[OK] Connected to MCP Server via stdio.")

            # Task 2: Demonstrate Tool Discovery
            print("\n--- Task 2: Tool Discovery ---")
            tools = await session.list_tools()
            for tool in tools.tools:
                print(f"Discovered Tool: [{tool.name}]")
                print(f"  Description: {tool.description}")
                print(f"  Input Schema: {tool.inputSchema}")

            # Task 2: Execute at least one tool via MCP protocol
            print("\n--- Task 2: Tool Invocation (calculate_grade) ---")
            # Score: 65, Max: 80
            response = await session.call_tool("calculate_grade", {"score": 65, "max_score": 80})
            print(f"Invocation Result: {response.content[0].text}")

            print("\n--- Task 2: Tool Invocation (get_paper_lookup) ---")
            # Code: 0625
            response = await session.call_tool("get_paper_lookup", {"subject_code": "0625"})
            print(f"Invocation Result: {response.content[0].text}")

            print("\n--- Task 2: Response Handling ---")
            print("Successfully captured and displayed structured responses from the MCP server.")

if __name__ == "__main__":
    asyncio.run(run_client())
