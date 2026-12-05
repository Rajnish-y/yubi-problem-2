"""Domain errors surfaced to callers instead of silently coercing bad data."""


class DataValidationError(ValueError):
    """Raised when an input violates the documented data contract."""


class UnsupportedInstrumentError(DataValidationError):
    """Raised when an instrument is outside the engine's supported scope."""

