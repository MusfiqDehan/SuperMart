"""Django middleware components."""

from shared.middleware.timezone import TimezoneMiddleware
from shared.middleware.timing import TimingMiddleware

__all__ = ["TimezoneMiddleware", "TimingMiddleware"]
