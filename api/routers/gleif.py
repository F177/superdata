"""GLEIF local-file endpoints."""
from functools import lru_cache
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/gleif", tags=["gleif"])


@lru_cache(maxsize=1)
def _cached_sample():
    from discovery.gleif import diverse_sample, _find_file
    if not _find_file():
        return None
    return diverse_sample(n=25, scan_limit=10_000)


@router.get("/sample")
def gleif_sample():
    """25 geographically diverse companies from the local GLEIF full file."""
    data = _cached_sample()
    if data is None:
        raise HTTPException(
            status_code=404,
            detail="GLEIF file not found. Expected: /app/*gleif-concatenated-file-lei2.xml",
        )
    return data


@router.get("/info")
def gleif_info():
    """Metadata about the local GLEIF file."""
    import glob, os
    matches = glob.glob("/app/*gleif-concatenated-file-lei2.xml")
    if not matches:
        return {"available": False}
    path = matches[0]
    size_gb = round(os.path.getsize(path) / 1e9, 2)
    filename = os.path.basename(path)
    return {
        "available": True,
        "filename": filename,
        "size_gb": size_gb,
        "record_count_header": 3_311_405,   # from <lei:RecordCount> in the file header
    }
