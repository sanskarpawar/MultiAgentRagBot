import pytest


@pytest.mark.asyncio
async def test_get_weather(client, auth_headers, monkeypatch):
    async def fake_get_current(self, city=None):
        return {
            "city": city or "London",
            "temp_c": 18.5,
            "description": "partly cloudy",
            "humidity": 60,
        }

    monkeypatch.setattr(
        "app.services.weather_service.WeatherService.get_current",
        fake_get_current,
    )

    response = client.get("/weather", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["city"] == "London"
    assert data["temp_c"] == 18.5
    assert data["description"] == "partly cloudy"
