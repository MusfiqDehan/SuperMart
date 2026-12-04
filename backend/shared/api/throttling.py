"""
Custom DRF throttle classes.

Rate-limit responses are handled by the global exception handler
(``shared.responses.handler.custom_exception_handler``). Do not import that
handler here — DRF reads DEFAULT_THROTTLE_CLASSES while loading
``rest_framework.views``, which would create a circular import.
"""

from rest_framework import throttling


class BurstAnonRateThrottle(throttling.AnonRateThrottle):
    """Short-window anonymous burst guard (default: 20/min)."""

    scope = "burst_anon"


class BurstUserRateThrottle(throttling.UserRateThrottle):
    """Short-window authenticated burst guard (default: 60/min)."""

    scope = "burst_user"
    # Class-level rate so checkout still works if DEFAULT_THROTTLE_RATES
    # was captured before `burst_user` was added to settings.
    rate = "120/minute"


class SustainedAnonRateThrottle(throttling.AnonRateThrottle):
    """Long-window anonymous sustained guard (default: 500/hour)."""

    scope = "sustained_anon"


class SustainedUserRateThrottle(throttling.UserRateThrottle):
    """Long-window authenticated sustained guard (default: 2000/hour)."""

    scope = "sustained_user"
