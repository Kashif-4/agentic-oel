import urllib.request
import urllib.parse
from mcp.server.fastmcp import FastMCP

# Create an MCP server named "ExternalWeatherService"
mcp = FastMCP("ExternalWeatherService")

# 1. Tool Registration
@mcp.tool()
def get_current_weather(location: str) -> str:
    """
    Fetches the current weather for a specified location using the actual wttr.in external API.
    """
    try:
        # URL encode the location to handle spaces/special characters
        safe_location = urllib.parse.quote(location)
        url = f"https://wttr.in/{safe_location}?format=3"
        
        # Make the actual external HTTP request
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response:
            weather_data = response.read().decode('utf-8').strip()
            
        return f"Weather Data from External API: {weather_data}"
    except Exception as e:
        return f"Failed to retrieve external weather data: {str(e)}"

if __name__ == "__main__":
    mcp.run(transport='stdio')
