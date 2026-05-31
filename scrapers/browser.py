"""
Tier 3 browser client — Camoufox (patched Firefox).
Used only for Cloudflare-protected or heavy JS targets (~20% of cases).
Requires: pip install camoufox && python -m camoufox fetch
"""
import asyncio
from datetime import datetime

from core.db.mongo import get_db


class BrowserNotAvailable(Exception):
    pass


async def _fetch_async(url: str) -> dict:
    try:
        from camoufox.async_api import AsyncCamoufox
    except ImportError:
        raise BrowserNotAvailable(
            "Camoufox not installed. Run: pip install camoufox && python -m camoufox fetch"
        )

    async with AsyncCamoufox(geoip=True, humanize=True) as browser:
        page = await browser.new_page()
        await page.goto(url, wait_until="networkidle", timeout=60_000)
        html = await page.content()
        cookies = await page.context.cookies()

    return {
        "html": html,
        "cookies": {c["name"]: c["value"] for c in cookies},
    }


def fetch(url: str, store: bool = True) -> dict:
    """
    Fetch with Camoufox browser. Returns {html, cookies}.
    cf_clearance will be in cookies if Cloudflare was cleared.
    """
    try:
        result = asyncio.run(_fetch_async(url))
    except BrowserNotAvailable:
        raise
    except Exception as e:
        raise RuntimeError(f"Browser fetch failed for {url}: {e}") from e

    if store:
        get_db()["raw_archive"].insert_one({
            "url": url,
            "timestamp": datetime.utcnow(),
            "status_code": 200,
            "headers": {},
            "body": result["html"].encode(),
            "content_type": "text/html",
            "extra": {"tier": "camoufox", "cookies": result["cookies"]},
        })

    return result
