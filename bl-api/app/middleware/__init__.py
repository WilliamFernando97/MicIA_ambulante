"""
Middleware de seguridad y funcionalidad para bl-api-farmamia.
"""

from .range_header_protection import RangeHeaderProtectionMiddleware

__all__ = [
    "RangeHeaderProtectionMiddleware",
]

