import json
import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP(
    "WeatherGeo",
    instructions=(
        "A real-time weather and geographic information server. "
        "Use this server to check live weather conditions, get forecasts, "
        "check air quality, and access city location data worldwide using the Open-Meteo API."
    ),
)

def _geocode_city(city: str) -> dict:
    """Helper to get lat/lon for any city in the world."""
    url = "https://geocoding-api.open-meteo.com/v1/search"
    response = httpx.get(url, params={"name": city, "count": 1, "language": "en", "format": "json"})
    response.raise_for_status()
    data = response.json()
    if not data.get("results"):
        raise ValueError(f"City '{city}' not found.")
    
    result = data["results"][0]
    return {
        "name": result["name"],
        "lat": result["latitude"],
        "lon": result["longitude"],
        "country": result.get("country", "Unknown"),
        "timezone": result.get("timezone", "UTC")
    }

def _get_wmo_description(code: int) -> str:
    """Convert WMO weather codes to human-readable strings."""
    mapping = {
        0: "Clear sky",
        1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
        45: "Fog", 48: "Depositing rime fog",
        51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
        61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
        71: "Slight snow fall", 73: "Moderate snow fall", 75: "Heavy snow fall",
        95: "Thunderstorm", 96: "Thunderstorm with slight hail", 99: "Thunderstorm with heavy hail"
    }
    return mapping.get(code, "Unknown weather condition")

@mcp.tool()
def get_current_weather(city: str) -> str:
    """
    Get the LIVE current weather conditions for ANY city in the world.
    
    Args:
        city: Name of the city (e.g., "London", "Tokyo", "Surat")
    """
    try:
        geo = _geocode_city(city)
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": geo["lat"],
            "longitude": geo["lon"],
            "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
            "timezone": geo["timezone"]
        }
        
        response = httpx.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        current = data.get("current", {})
        return json.dumps({
            "city": geo["name"],
            "country": geo["country"],
            "temperature_celsius": current.get("temperature_2m"),
            "condition": _get_wmo_description(current.get("weather_code", -1)),
            "humidity_percent": current.get("relative_humidity_2m"),
            "wind_speed_kmh": current.get("wind_speed_10m"),
            "timestamp": current.get("time")
        }, indent=2)
    except Exception as e:
        return f"Error fetching current weather: {str(e)}"

@mcp.tool()
def get_forecast(city: str, days: int = 3) -> str:
    """
    Get a REAL multi-day weather forecast for any city.
    
    Args:
        city: Name of the city
        days: Number of days to forecast (1 to 7)
    """
    try:
        days = max(1, min(days, 7))
        geo = _geocode_city(city)
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": geo["lat"],
            "longitude": geo["lon"],
            "daily": "weather_code,temperature_2m_max,temperature_2m_min",
            "timezone": geo["timezone"],
            "forecast_days": days
        }
        
        response = httpx.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        daily = data.get("daily", {})
        times = daily.get("time", [])
        codes = daily.get("weather_code", [])
        t_max = daily.get("temperature_2m_max", [])
        t_min = daily.get("temperature_2m_min", [])
        
        forecast = []
        for i in range(len(times)):
            forecast.append({
                "date": times[i],
                "high_c": t_max[i] if i < len(t_max) else None,
                "low_c": t_min[i] if i < len(t_min) else None,
                "condition": _get_wmo_description(codes[i]) if i < len(codes) else "Unknown"
            })
            
        return json.dumps({
            "city": geo["name"],
            "country": geo["country"],
            "forecast": forecast
        }, indent=2)
    except Exception as e:
        return f"Error fetching forecast: {str(e)}"

@mcp.tool()
def get_air_quality(city: str) -> str:
    """
    Get the REAL LIVE Air Quality Index (US AQI) for any city.
    
    Args:
        city: Name of the city
    """
    try:
        geo = _geocode_city(city)
        url = "https://air-quality-api.open-meteo.com/v1/air-quality"
        params = {
            "latitude": geo["lat"],
            "longitude": geo["lon"],
            "current": "us_aqi",
            "timezone": geo["timezone"]
        }
        
        response = httpx.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        aqi = data.get("current", {}).get("us_aqi")
        
        if aqi is None:
            return json.dumps({"city": geo["name"], "error": "AQI data not available for this location."})
            
        if aqi <= 50:
            level = "Good"
        elif aqi <= 100:
            level = "Moderate"
        elif aqi <= 150:
            level = "Unhealthy for Sensitive Groups"
        elif aqi <= 200:
            level = "Unhealthy"
        elif aqi <= 300:
            level = "Very Unhealthy"
        else:
            level = "Hazardous"
            
        return json.dumps({
            "city": geo["name"],
            "country": geo["country"],
            "us_aqi": aqi,
            "level": level
        }, indent=2)
    except Exception as e:
        return f"Error fetching air quality: {str(e)}"

@mcp.resource("weather://global/stations")
def weather_stations_resource() -> str:
    """Read-only weather station reference directory."""
    return json.dumps({
        "stations": [
            {"city": "Tokyo", "lat": 35.6762, "lon": 139.6503},
            {"city": "London", "lat": 51.5074, "lon": -0.1278},
            {"city": "New York", "lat": 40.7128, "lon": -74.0060},
            {"city": "Mumbai", "lat": 19.0760, "lon": 72.8777},
            {"city": "Sydney", "lat": -33.8688, "lon": 151.2093}
        ]
    }, indent=2)


@mcp.prompt()
def travel_planner(destination: str, duration_days: str) -> str:
    """
    Help plan a trip by considering live weather conditions.
    
    Args:
        destination: The city the user is traveling to
        duration_days: How many days they are staying
    """
    return f"You are an expert travel planner. The user is traveling to {destination} for {duration_days} days.\n\n" \
           "Please do the following:\n" \
           "1. Use the `get_current_weather` tool to see what it's like right now.\n" \
           "2. Use the `get_forecast` tool to get the weather for their trip duration.\n" \
           "3. Use the `get_air_quality` tool to check for health advisories.\n" \
           "4. Based on this LIVE data, recommend what type of clothing they should pack.\n" \
           "5. Suggest two indoor or outdoor activities suitable for the forecasted weather.\n\n" \
           "Be specific and use the real data returned by the tools!"

if __name__ == "__main__":
    mcp.run()
