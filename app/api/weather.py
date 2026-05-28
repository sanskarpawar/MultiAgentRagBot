from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.config import Settings, get_settings
from app.dependencies import get_current_user
from app.schemas.weather import WeatherResponse
from app.services.weather_service import WeatherService

router = APIRouter(tags=["weather"])


def get_weather_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> WeatherService:
    return WeatherService(settings)


@router.get("/weather", response_model=WeatherResponse)
async def get_weather(
    _: Annotated[str, Depends(get_current_user)],
    weather_service: Annotated[WeatherService, Depends(get_weather_service)],
    city: str | None = Query(default=None),
) -> WeatherResponse:
    data = await weather_service.get_current(city)
    return WeatherResponse(**data)
