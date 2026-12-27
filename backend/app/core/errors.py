"""Errors that are safe to show to the user.

Services raise these; main.py turns them into JSON responses. Anything else is
treated as a bug: logged with a traceback and shown as a generic 500.
"""


class AppError(Exception):
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    status_code = 409


class InvalidFileError(AppError):
    """The upload was refused before processing (wrong type, too big, ...)."""

    status_code = 422


class ExtractionError(AppError):
    """The file was accepted, but no text could be extracted from it."""


class SearchUnavailableError(AppError):
    """The embedding model or the vector database cannot be used right now."""

    status_code = 503


class LlmError(AppError):
    """The language model provider refused the request or could not be reached."""

    status_code = 502
