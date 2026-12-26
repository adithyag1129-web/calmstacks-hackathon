"""Bounded reading of uploaded evidence."""
from __future__ import annotations

from fastapi import UploadFile

from app.errors import EvidenceTooLargeError


async def read_limited(file: UploadFile, limit: int) -> bytes:
    """Read an upload, refusing anything over ``limit`` bytes instead of loading it all."""
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise EvidenceTooLargeError(
            "the evidence is larger than the %d byte limit" % limit,
            detail="TRACE_MAX_EVIDENCE_BYTES=%d" % limit,
        )
    return data
