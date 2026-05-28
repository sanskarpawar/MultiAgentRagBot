import httpx

from app.config import Settings


class WeatherService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def get_current(self, city: str | None = None) -> dict:
        target_city = city or self._settings.weather_city
        if not self._settings.openweather_api_key:
            return {
                "city": target_city,
                "temp_c": 20.0,
                "description": "clear sky (mock - set OPENWEATHER_API_KEY)",
                "humidity": 50,
            }

        url = "https://api.openweathermap.org/data/2.5/weather"
        params = {
            "q": target_city,
            "appid": self._settings.openweather_api_key,
            "units": "metric",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

        weather = data.get("weather", [{}])[0]
        main = data.get("main", {})
        return {
            "city": data.get("name", target_city),
            "temp_c": float(main.get("temp", 0)),
            "description": weather.get("description", "unknown"),
            "humidity": main.get("humidity"),
        }
