"""Collect severe for an explicitly supplied region; import has no side effects."""
from regional_medical_api import API_BASE, OPERATIONS, MedicalApiClient, collector_main, validate_region

API_URL = API_BASE + OPERATIONS["severe"]


def fetch_severe_conditions(stage1, stage2, *, client=None, service_key=None, transport=None, sm_type=None):
    region = validate_region({"stage1": stage1, "stage2": stage2})
    client = client or MedicalApiClient(service_key, transport=transport, severe_sm_type=sm_type)
    return client.fetch_severe(region) if sm_type is None else client.fetch_severe(region, sm_type=sm_type)


def main(argv=None):
    return collector_main("severe", argv)


if __name__ == "__main__":
    raise SystemExit(main())
