"""
Raw response archive — every scraped response stored to MongoDB before parsing.
Enables full replay without re-scraping.
"""
from datetime import datetime

from core.db.mongo import get_db


def archive(url: str, response, extra: dict | None = None) -> str:
    """Store raw HTTP response. Returns MongoDB _id as string."""
    db = get_db()
    result = db["raw_archive"].insert_one({
        "url": url,
        "timestamp": datetime.utcnow(),
        "status_code": response.status_code,
        "headers": dict(response.headers),
        "body": response.content,
        "content_type": response.headers.get("content-type", ""),
        "extra": extra or {},
    })
    return str(result.inserted_id)


def get_archived(url: str, limit: int = 1) -> list[dict]:
    """Retrieve archived responses for a URL, newest first."""
    db = get_db()
    return list(
        db["raw_archive"]
        .find({"url": url}, {"_id": 0})
        .sort("timestamp", -1)
        .limit(limit)
    )
