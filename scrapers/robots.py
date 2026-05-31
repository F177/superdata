"""
robots.txt compliance — cached per base URL.
Uses stdlib urllib so it doesn't consume our curl_cffi quota.
"""
import urllib.error
import urllib.request
import urllib.robotparser
from functools import lru_cache
from urllib.parse import urlparse

BOT_NAME = "SuperDataBot"


@lru_cache(maxsize=256)
def _parser(base_url: str) -> urllib.robotparser.RobotFileParser:
    rp = urllib.robotparser.RobotFileParser()
    robots_url = f"{base_url}/robots.txt"
    rp.set_url(robots_url)
    try:
        with urllib.request.urlopen(robots_url, timeout=10) as f:
            rp.parse(f.read().decode("utf-8").splitlines())
    except urllib.error.HTTPError as e:
        # 404 / 403 / 401 on robots.txt itself means "no rules" → allow all
        rp.allow_all = True
    except Exception:
        # network error → assume allowed
        rp.allow_all = True
    return rp


def is_allowed(url: str) -> bool:
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    return _parser(base).can_fetch(BOT_NAME, url)
