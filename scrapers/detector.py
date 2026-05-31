"""
Detect which anti-bot system is protecting a target, from the response alone.
Called after every fetch — zero network overhead.
"""

PROTECTIONS: dict[str, callable] = {
    "akamai":      lambda r: "_abck" in r.cookies,
    "cloudflare":  lambda r: "cf_clearance" in r.cookies or "cf-ray" in r.headers,
    "datadome":    lambda r: any(k.startswith("__ddg") for k in r.cookies),
    "perimeterx":  lambda r: any(k.startswith("__px") or k.startswith("px_") for k in r.cookies),
    "rate_limited": lambda r: r.status_code == 429,
}


def detect(response) -> str:
    """Return protection name or 'none'."""
    for name, check in PROTECTIONS.items():
        try:
            if check(response):
                return name
        except Exception:
            pass
    return "none"
