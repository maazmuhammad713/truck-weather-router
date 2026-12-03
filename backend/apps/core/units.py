METERS_PER_MILE = 1609.344
EARTH_RADIUS_MILES = 3958.7613
POUNDS_PER_METRIC_TON = 2204.62262
SECONDS_PER_HOUR = 3600


def meters_to_miles(meters: float) -> float:
    return meters / METERS_PER_MILE


def miles_to_meters(miles: float) -> float:
    return miles * METERS_PER_MILE


def pounds_to_metric_tons(pounds: float) -> float:
    return pounds / POUNDS_PER_METRIC_TON


MILLIMETERS_PER_INCH = 25.4
KILOMETERS_PER_MILE = METERS_PER_MILE / 1000


def kmh_to_mph(kmh: float) -> float:
    return kmh / KILOMETERS_PER_MILE


def mm_to_inches(mm: float) -> float:
    return mm / MILLIMETERS_PER_INCH
