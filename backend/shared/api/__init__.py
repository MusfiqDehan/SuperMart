"""DRF API utilities (throttling, etc.)."""

from shared.api.throttling import (
    BurstAnonRateThrottle,
    BurstUserRateThrottle,
    SustainedAnonRateThrottle,
    SustainedUserRateThrottle,
)


def throttle_exception_handler(*args, **kwargs):
    # Imported lazily so DRF can load throttle classes while
    # ``shared.responses.handler`` is still initializing.
    from shared.responses.handler import custom_exception_handler

    return custom_exception_handler(*args, **kwargs)


__all__ = [
    "BurstAnonRateThrottle",
    "BurstUserRateThrottle",
    "SustainedAnonRateThrottle",
    "SustainedUserRateThrottle",
    "throttle_exception_handler",
]
