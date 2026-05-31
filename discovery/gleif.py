"""Stream-parse the GLEIF concatenated LEI file.

Uses lxml iterparse with tag filter — only LEIRecord end-events fire,
all other elements are skipped at the C level. Memory stays flat.
"""
from __future__ import annotations

import glob
import os
from typing import Iterator

NS  = "http://www.gleif.org/data/schema/leidata/2016"
TAG = f"{{{NS}}}LEIRecord"
_GLEIF_GLOB = os.getenv("GLEIF_FILE", "/app/*gleif-concatenated-file-lei2.xml")


def _find_file() -> str | None:
    matches = glob.glob(_GLEIF_GLOB)
    return matches[0] if matches else None


def _t(elem, local: str) -> str | None:
    if elem is None:
        return None
    child = elem.find(f"{{{NS}}}{local}")
    return child.text.strip() if child is not None and child.text else None


def _addr(elem, local: str) -> dict | None:
    """Extract a full address block (LegalAddress or HeadquartersAddress)."""
    if elem is None:
        return None
    block = elem.find(f"{{{NS}}}{local}")
    if block is None:
        return None
    return {
        "line1":       _t(block, "FirstAddressLine"),
        "line2":       _t(block, "AdditionalAddressLine"),
        "city":        _t(block, "City"),
        "region":      _t(block, "Region"),
        "country":     _t(block, "Country"),
        "postal_code": _t(block, "PostalCode"),
    }


def _parse_record(elem) -> dict:
    entity = elem.find(f"{{{NS}}}Entity")
    reg    = elem.find(f"{{{NS}}}Registration")

    ra = entity.find(f"{{{NS}}}RegistrationAuthority") if entity else None
    lf = entity.find(f"{{{NS}}}LegalForm")             if entity else None
    va = reg.find(f"{{{NS}}}ValidationAuthority")      if reg    else None

    legal_addr = _addr(entity, "LegalAddress")
    hq_addr    = _addr(entity, "HeadquartersAddress")

    # Collapse HQ to None if identical to legal address
    hq_display = None
    if hq_addr and hq_addr != legal_addr:
        hq_display = hq_addr

    return {
        # Identity
        "lei":                          _t(elem,   "LEI"),
        "name":                         _t(entity, "LegalName"),
        # Addresses
        "legal_address":                legal_addr,
        "hq_address":                   hq_display,
        # Entity metadata
        "jurisdiction":                 _t(entity, "LegalJurisdiction"),
        "category":                     _t(entity, "EntityCategory"),
        "legal_form_code":              _t(lf,     "EntityLegalFormCode"),
        "legal_form":                   _t(lf,     "OtherLegalForm"),
        "entity_status":                _t(entity, "EntityStatus"),
        "created":                      (_t(entity, "EntityCreationDate") or "")[:10],
        # National registry cross-reference
        "registry_authority_id":        _t(ra,     "RegistrationAuthorityID"),
        "registry_entity_id":           _t(ra,     "RegistrationAuthorityEntityID"),
        # LEI registration
        "registration_status":          _t(reg,    "RegistrationStatus"),
        "initial_registration_date":    (_t(reg,   "InitialRegistrationDate") or "")[:10],
        "last_updated":                 (_t(reg,   "LastUpdateDate") or "")[:10],
        "next_renewal_date":            (_t(reg,   "NextRenewalDate") or "")[:10],
        "managing_lou":                 _t(reg,    "ManagingLOU"),
        "validation_sources":           _t(reg,    "ValidationSources"),
        "validation_authority_id":      _t(va,     "ValidationAuthorityID"),
        "validation_authority_entity_id": _t(va,   "ValidationAuthorityEntityID"),
    }


def stream_records(
    limit: int = 100,
    status_filter: tuple[str, ...] = ("ACTIVE",),
    reg_filter: tuple[str, ...] = ("ISSUED",),
) -> Iterator[dict]:
    """Yield up to `limit` matching LEI records, constant memory."""
    from lxml import etree

    path = _find_file()
    if not path:
        return

    count = 0
    for _event, elem in etree.iterparse(path, events=("end",), tag=TAG, recover=True):
        entity_status = _t(elem.find(f"{{{NS}}}Entity"), "EntityStatus")
        reg_status    = _t(elem.find(f"{{{NS}}}Registration"), "RegistrationStatus")

        if status_filter and entity_status not in status_filter:
            elem.clear()
            while elem.getprevious() is not None:
                del elem.getparent()[0]
            continue
        if reg_filter and reg_status not in reg_filter:
            elem.clear()
            while elem.getprevious() is not None:
                del elem.getparent()[0]
            continue

        yield _parse_record(elem)

        elem.clear()
        while elem.getprevious() is not None:
            del elem.getparent()[0]

        count += 1
        if count >= limit:
            break


def diverse_sample(n: int = 25, scan_limit: int = 5_000) -> list[dict]:
    """Return n records covering as many different countries as possible."""
    seen: dict[str, dict] = {}
    extra: list[dict] = []

    for rec in stream_records(limit=scan_limit):
        country = (rec.get("legal_address") or {}).get("country") or "??"
        if country not in seen:
            seen[country] = rec
            if len(seen) >= n:
                break
        elif len(seen) + len(extra) < n * 2:
            extra.append(rec)

    result = list(seen.values())
    if len(result) < n:
        result.extend(extra[: n - len(result)])
    return result[:n]
