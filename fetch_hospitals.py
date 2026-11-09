"""Explicit nationwide collection; validated NEW snapshots only, no import I/O."""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from regional_medical_api import MedicalApiClient, MedicalApiError, validate_hospital_rows

BASE_DIR = Path(__file__).resolve().parent
PAGE_SIZE = 100
MAX_PAGES = 50


def fetch_hospitals(service_key=None, *, transport=None, client=None, page_size=PAGE_SIZE, max_pages=MAX_PAGES):
    """Return only a complete unique collection, or raise a controlled error."""
    client = client or MedicalApiClient(service_key, transport=transport, page_size=page_size, max_pages=max_pages)
    rows = client.fetch_hospitals()
    return rows, len(rows)


def save_snapshot(hospitals, total_count, output_path=None):
    """Never replace an existing file, including the original 530-hospital list."""
    if output_path is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        output_path = BASE_DIR / "output" / f"hospital_api_nationwide_{stamp}_{uuid4().hex[:8]}.json"
    output_path = Path(output_path)
    if output_path.exists():
        raise FileExistsError("Existing data is protected")
    if output_path.resolve() == (BASE_DIR / "hospital_api_nationwide.json").resolve():
        raise ValueError("The reference dataset is protected")
    if output_path.suffix.lower() != ".json":
        raise ValueError("Snapshot must be a new .json file")
    validate_hospital_rows(hospitals, total_count)
    encoded = json.dumps(hospitals, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    with output_path.open("x", encoding="utf-8") as stream:
        stream.write(encoded)
    return output_path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New snapshot path; default a unique file in output/")
    args = parser.parse_args(argv)
    try:
        if args.output and args.output.exists():
            raise FileExistsError("Existing data is protected")
        hospitals, total_count = fetch_hospitals(os.getenv("NMC_API_KEY"))
        output = save_snapshot(hospitals, total_count, args.output)
    except (MedicalApiError, OSError, ValueError) as error:
        reason = error.code if isinstance(error, MedicalApiError) else type(error).__name__
        print(f"수집 실패: {reason}; 기존 데이터는 보존됩니다.", file=sys.stderr)
        return 1
    print(f"검증된 병원 {total_count}곳; 신규 스냅샷: {output.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
