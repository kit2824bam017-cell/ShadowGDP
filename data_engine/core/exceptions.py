from __future__ import annotations


class DataEngineError(Exception):
    """Base exception for all SHADOWGDP data ingestion errors."""


class ConfigurationError(DataEngineError):
    """Raised when source configuration or required settings are invalid."""


class AuthenticationError(DataEngineError):
    """Raised when external provider authentication is missing or rejected."""


class DownloadError(DataEngineError):
    """Raised when retrieving remote source assets fails."""


class ParsingError(DataEngineError):
    """Raised when a downloaded document or payload cannot be parsed safely."""


class ValidationError(DataEngineError):
    """Raised when structural or statistical data validation fails critically."""


class PersistenceError(DataEngineError):
    """Raised when persisting observations or snapshots fails."""
