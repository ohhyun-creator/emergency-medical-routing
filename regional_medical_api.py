"""Regional NMC medical data collection with injectable HTTP transport.

No environment or credential files are accessed on import. Live requests occur
only when a caller explicitly constructs a client and invokes a fetch method.
"""

import argparse
import json
import math
import os
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

API_BASE = "https://apis.data.go.kr/B552657/ErmctInfoInqireService/"
OPERATIONS = {"resources": "getEmrrmRltmUsefulSckbdInfoInqire", "severe": "getSrsillDissAceptncPosblInfoInqire"}


class MedicalApiError(Exception):
    """Controlled reason only; never include a URL, service key or response body."""
    def __init__(self, code, partial_records=None):
        super().__init__(code)
        self.code = code
        self.partial_records = partial_records or []


def validate_region(region):
    if not isinstance(region, dict) or any(not isinstance(region.get(k), str) or not region[k].strip() for k in ("stage1", "stage2")):
        raise ValueError("Region requires nonblank stage1 and stage2")
    return {k: region[k].strip() for k in ("stage1", "stage2")}


def _http_get(url, params, timeout):
    with urlopen(url + "?" + urlencode(params), timeout=timeout) as response:
        return response.read()


class MedicalApiClient:
    def __init__(self, service_key, *, transport=None, page_size=100, max_pages=30, timeout=20, clock=None):
        if not isinstance(service_key, str) or not service_key.strip():
            raise MedicalApiError("missing_credentials")
        if any(type(n) is not int or n <= 0 for n in (page_size, max_pages)):
            raise ValueError("Page size and maximum pages must be positive integers")
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Timeout must be finite and positive")
        self._service_key = service_key
        self._transport = transport or _http_get
        self.page_size, self.max_pages, self.timeout = page_size, max_pages, timeout
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def fetch_resources(self, region):
        return self._fetch("resources", validate_region(region))

    def fetch_severe(self, region):
        return self._fetch("severe", validate_region(region))

    def _fetch(self, kind, region):
        rows, expected_total = [], None
        try:
            for page in range(1, self.max_pages + 1):
                params = {"serviceKey": self._service_key, "STAGE1": region["stage1"], "STAGE2": region["stage2"],
                          "pageNo": page, "numOfRows": self.page_size}
                try:
                    payload = self._transport(API_BASE + OPERATIONS[kind], params, self.timeout)
                except Exception:
                    raise MedicalApiError("transport_error") from None
                try:
                    root = ET.fromstring(payload)
                except (ET.ParseError, TypeError, ValueError):
                    raise MedicalApiError("invalid_xml") from None
                for node in root.iter():
                    node.tag = node.tag.split("}")[-1]
                code = root.findtext(".//resultCode")
                if code is None:
                    raise MedicalApiError("invalid_response")
                if code.strip() not in ("00", "0"):
                    raise MedicalApiError("api_error")
                if root.find(".//items") is None:
                    raise MedicalApiError("invalid_response")
                echoed_page = root.findtext(".//pageNo")
                if echoed_page is None:
                    raise MedicalApiError("missing_page_number")
                if not echoed_page.strip().isascii() or not echoed_page.strip().isdigit() or int(echoed_page.strip()) != page:
                    raise MedicalApiError("pagination_mismatch")
                total_text = root.findtext(".//totalCount")
                if total_text is None:
                    raise MedicalApiError("missing_total_count")
                if not total_text.strip().isascii() or not total_text.strip().isdigit():
                    raise MedicalApiError("invalid_total_count")
                total = int(total_text.strip())
                if expected_total is not None and total != expected_total:
                    raise MedicalApiError("changing_total_count")
                expected_total = total
                items = root.findall(".//items/item")
                if len(items) > self.page_size:
                    raise MedicalApiError("pagination_mismatch")
                collected = self._clock()
                if not isinstance(collected, datetime) or collected.tzinfo is None or collected.utcoffset() is None:
                    raise ValueError("Collection clock must have timezone")
                fetched_at = collected.astimezone(timezone.utc).isoformat(timespec="seconds")
                for item in items:
                    fields = [{"name": child.tag, "raw": child.text} for child in item]
                    if len({field["name"].lower() for field in fields}) != len(fields):
                        # No arbitrary hpid/value can be selected from a conflicting item.
                        rows.append({"_xml_fields": fields, "_fetched_at_utc": fetched_at,
                                     "_parse_status": "duplicate_xml_fields"})
                        raise MedicalApiError("duplicate_xml_fields")
                    row = {child.tag: child.text for child in item}
                    row["_fetched_at_utc"] = fetched_at
                    rows.append(row)
                if len(rows) > expected_total:
                    raise MedicalApiError("pagination_mismatch")
                if len(rows) == expected_total:
                    return rows
                if not items:
                    raise MedicalApiError("incomplete_response")
            raise MedicalApiError("page_limit")
        except MedicalApiError as error:
            error.partial_records = rows
            raise


def collector_main(kind, argv=None):
    """Explicit live collector entry point; never loads .env or overwrites JSON."""
    parser = argparse.ArgumentParser(description="Collect medical data for an explicit administrative region")
    parser.add_argument("--stage1", required=True)
    parser.add_argument("--stage2", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        region = validate_region({"stage1": args.stage1, "stage2": args.stage2})
        if args.output.exists():
            raise FileExistsError("Output exists")
        if args.output.suffix.lower() != ".json":
            raise ValueError("Output must be a new .json file")
        client = MedicalApiClient(os.getenv("NMC_API_KEY"))
        records = client.fetch_resources(region) if kind == "resources" else client.fetch_severe(region)
        encoded = json.dumps(records, ensure_ascii=False, indent=2, allow_nan=False)
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(encoded + "\n")
    except (MedicalApiError, OSError, ValueError) as error:
        reason = error.code if isinstance(error, MedicalApiError) else type(error).__name__
        print(f"Collection failed: {reason}", file=sys.stderr)
        return 1
    print(f"Collected records: {len(records)}; output: {args.output.name}")
    return 0
