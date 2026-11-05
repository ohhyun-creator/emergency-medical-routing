"""Collect resources for an explicitly supplied region; import has no side effects."""
from regional_medical_api import API_BASE, OPERATIONS, MedicalApiClient, collector_main, validate_region

API_URL = API_BASE + OPERATIONS["resources"]


def fetch_emergency_beds(stage1, stage2, *, client=None, service_key=None, transport=None):
    region = validate_region({"stage1": stage1, "stage2": stage2})
    client = client or MedicalApiClient(service_key, transport=transport)
    return client.fetch_resources(region)


def main(argv=None):
    return collector_main("resources", argv)


if __name__ == "__main__":
    raise SystemExit(main())
