"""Export common medical JSON using local files only; never overwrite output."""

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medical_data import FreshnessPolicy, normalize_dataset

BASE_DIR = Path(__file__).resolve().parent


def _load_array(path):
    if path.suffix.lower() != ".json":
        raise ValueError("Input must be a .json file")
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, list):
        raise ValueError("Input must be a JSON array")
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hospitals", type=Path, default=BASE_DIR / "hospital_api_nationwide.json")
    parser.add_argument("--resources", type=Path, default=BASE_DIR / "emergency_beds_sample.json")
    parser.add_argument("--severe", type=Path, default=BASE_DIR / "severe_conditions_sample.json")
    parser.add_argument("--output", type=Path, required=True, help="New .json file; existing files are refused")
    parser.add_argument("--max-age-minutes", type=float, default=60)
    parser.add_argument("--max-future-skew-seconds", type=float, default=300)
    parser.add_argument("--source-offset-hours", type=float, default=9, help="Timezone assumption for hvidate without timezone")
    parser.add_argument("--now", help="Timezone-aware ISO reference time; default current UTC")
    args = parser.parse_args(argv)
    try:
        policy = FreshnessPolicy(
            max_age_seconds=args.max_age_minutes * 60,
            max_future_skew_seconds=args.max_future_skew_seconds,
            source_timezone=timezone(timedelta(hours=args.source_offset_hours)),
        )
        now = datetime.fromisoformat(args.now.replace("Z", "+00:00")) if args.now else None
        if now is not None and (now.tzinfo is None or now.utcoffset() is None):
            raise ValueError("--now requires an explicit timezone")
        if args.output.suffix.lower() != ".json":
            raise ValueError("Output must be a .json file")
        if args.output.exists():
            raise FileExistsError("Existing output is protected")
        result = normalize_dataset(_load_array(args.hospitals), _load_array(args.resources),
                                   _load_array(args.severe), now=now, policy=policy)
        # Serialize before opening so invalid/non-JSON numbers cannot leave a partial export.
        encoded = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(encoded)
    except (OSError, ValueError, OverflowError) as error:
        # Deliberately omit input contents and credentials from errors.
        print(f"Local normalization failed: {type(error).__name__}", file=sys.stderr)
        return 1
    print(f"Normalized hospitals: {len(result['hospitals'])}; output: {args.output.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
