"""Weather capability — current conditions and forecast."""

import json
import urllib.request

from vijay.core.capabilities import BaseTool, ToolSpec, ToolResult
from vijay.core.registry import ToolRegistry


@ToolRegistry.register("weather")
class WeatherTool(BaseTool):
    tool_id = "weather"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="weather",
            description="Get current weather for a city",
            priority=40,
            timeout_seconds=15,
            metadata={"keywords": ["weather", "temperature", "forecast", "rain", "sunny"]},
        )

    def execute(self, **params) -> ToolResult:
        text = params.get("text", "").strip()
        if not text or text.lower() in ("weather", "forecast"):
            return _weather_by_ip()
        for prefix in ["weather in ", "weather for ", "weather ", "forecast in ", "forecast for "]:
            if text.lower().startswith(prefix):
                city = text[len(prefix):].strip()
                if city:
                    return _fetch_weather(city)
        return _fetch_weather(text)


def _weather_by_ip() -> ToolResult:
    try:
        req = urllib.request.Request("http://ip-api.com/json", headers={"User-Agent": "VIJAY/1.0"})
        r = urllib.request.urlopen(req, timeout=5)
        loc = json.loads(r.read())
        city = loc.get("city", "")
        if city:
            return _fetch_weather(city)
    except Exception:
        pass
    return ToolResult(success=False, output='Try "weather in London"')


def _fetch_weather(city: str) -> ToolResult:
    try:
        geo_req = urllib.request.Request(
            f"https://geocoding-api.open-meteo.com/v1/search?name={urllib.parse.quote(city)}&count=1",
            headers={"User-Agent": "VIJAY/1.0"},
        )
        geo_r = urllib.request.urlopen(geo_req, timeout=5)
        geo_data = json.loads(geo_r.read())
        if not geo_data.get("results"):
            return ToolResult(success=False, output=f"City '{city}' not found")
        lat = geo_data["results"][0]["latitude"]
        lon = geo_data["results"][0]["longitude"]
        name = geo_data["results"][0].get("name", city)
        country = geo_data["results"][0].get("country", "")
    except Exception as e:
        return ToolResult(success=False, output=f"Could not find city: {e}")

    try:
        w_req = urllib.request.Request(
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            f"&current=temperature_2m,relative_humidity_2m,apparent_temperature,"
            f"weather_code,wind_speed_10m,pressure_msl",
            headers={"User-Agent": "VIJAY/1.0"},
        )
        w_r = urllib.request.urlopen(w_req, timeout=5)
        w_data = json.loads(w_r.read())
        current = w_data.get("current", {})
        temp = current.get("temperature_2m", "?")
        feels_like = current.get("apparent_temperature", "?")
        humidity = current.get("relative_humidity_2m", "?")
        wind = current.get("wind_speed_10m", "?")
        pressure = current.get("pressure_msl", "?")
        code = current.get("weather_code", 0)
        condition = _weather_code(int(code))
        return ToolResult(success=True, output=(
            f"Weather in {name}, {country}: {condition}\n"
            f"Temperature: {temp}°C (feels like {feels_like}°C)\n"
            f"Humidity: {humidity}% | Wind: {wind} km/h | Pressure: {pressure} hPa"
        ))
    except Exception as e:
        return ToolResult(success=False, output=f"Weather fetch failed: {e}")


def _weather_code(code: int) -> str:
    codes = {
        0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
        45: "Foggy", 48: "Depositing rime fog",
        51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
        56: "Light freezing drizzle", 57: "Dense freezing drizzle",
        61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
        66: "Light freezing rain", 67: "Heavy freezing rain",
        71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
        77: "Snow grains",
        80: "Slight rain showers", 81: "Moderate rain showers", 82: "Violent rain showers",
        85: "Slight snow showers", 86: "Heavy snow showers",
        95: "Thunderstorm", 96: "Thunderstorm with slight hail", 99: "Thunderstorm with heavy hail",
    }
    return codes.get(code, "Unknown")


import urllib.parse
