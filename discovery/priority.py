"""Priority score for the discovery queue — higher = scrape sooner."""


def score(stub: dict) -> float:
    s = 0.0
    if stub.get("cik"):                         s += 3  # SEC filer → data-rich
    if stub.get("lei"):                         s += 2
    if stub.get("isin"):                        s += 2  # listed company
    if (stub.get("employees_est") or 0) > 1000: s += 1
    return s
