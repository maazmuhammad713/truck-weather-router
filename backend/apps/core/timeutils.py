from datetime import UTC, datetime, timedelta

ONE_HOUR = timedelta(hours=1)


def floor_hour(moment: datetime) -> datetime:
    """The start of the UTC hour containing `moment`."""
    return moment.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


def ceil_hour(moment: datetime) -> datetime:
    """The first whole UTC hour at or after `moment`."""
    floored = floor_hour(moment)
    return floored if floored == moment else floored + ONE_HOUR
