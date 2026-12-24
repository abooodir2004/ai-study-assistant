"""Request checks that run before any endpoint."""

from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import Settings

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
OVERHEAD_BYTES = 1024 * 1024  # multipart boundaries and form fields


async def guard_request(request: Request, call_next, settings: Settings):
    if request.method not in SAFE_METHODS:
        # CORS stops other sites *reading* our responses, but a browser still *sends*
        # a cross-site form upload. Checking Origin blocks that (CSRF).
        origin = request.headers.get("origin")
        if origin is not None and origin not in settings.origins:
            return JSONResponse({"detail": "Requests from this origin are not allowed."}, 403)

        # Refuse oversized bodies from the header, before reading them to disk.
        if request.headers.get("transfer-encoding"):
            return JSONResponse({"detail": "Content-Length is required."}, 411)
        limit = settings.max_upload_mb * settings.max_files_per_upload * 1024 * 1024
        length = request.headers.get("content-length", "0")
        if not length.isdigit() or int(length) > limit + OVERHEAD_BYTES:
            return JSONResponse({"detail": "The upload is too large."}, 413)
    return await call_next(request)
