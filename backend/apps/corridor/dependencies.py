from apps.corridor.services import CorridorForecaster
from apps.integrations import factory


def corridor_forecaster() -> CorridorForecaster:
    return CorridorForecaster(factory.weather_provider())
