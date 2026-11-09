import json
import unittest
from pathlib import Path

from hospital_search import find_nearby_hospitals, resolve_region


def base(hpid, lat=37.0, lon=127.0, address="경기도 용인시 처인구 도로 1"):
    return {"hpid": hpid, "dutyName": hpid, "wgs84Lat": str(lat), "wgs84Lon": str(lon), "dutyAddr": address}


class SearchTests(unittest.TestCase):
    def test_distance_first_includes_city_and_province_boundaries(self):
        rows = [base("A", lon=127.01), base("B", lon=126.99, address="충청북도 진천군 도로 1"),
                base("C", lon=127.02, address="경기도 안성시 도로 2")]
        result = find_nearby_hospitals(rows, 37, 127, candidate_limit=3, final_limit=1)
        self.assertEqual(len(result["candidates"]), 3)
        self.assertEqual({(r["stage1"], r["stage2"]) for r in result["regions"]},
                         {("경기도", "용인시 처인구"), ("충청북도", "진천군"), ("경기도", "안성시")})
        self.assertEqual(result["final_limit"], 1)
        self.assertEqual(result["candidate_limit"], 3)

    def test_duplicate_ids_and_invalid_coordinates_are_quarantined(self):
        rows = [base("A"), base("A", lat=38), base("B"), base("C", lat="nan"), base("D", lat=True)]
        rows[-1]["wgs84Lat"] = True
        result = find_nearby_hospitals(rows, 37, 127, candidate_limit=3, final_limit=1)
        self.assertEqual([h["hospital_id"] for h in result["candidates"]], ["B"])
        self.assertEqual(result["validation"]["duplicate_ids"], ["A"])
        self.assertEqual(len(result["validation"]["invalid_coordinates"]), 2)
        self.assertEqual(len(result["validation"]["duplicate_records"]["A"]), 2)

    def test_radius_expansion_and_limits(self):
        rows = [base("A"), base("B", lat=37.3), base("C", lat=38)]
        result = find_nearby_hospitals(rows, 37, 127, search_radii_km=(5, 50, 100), candidate_limit=2, final_limit=1)
        self.assertEqual(result["search_radius_km"], 50)
        self.assertEqual([h["hospital_id"] for h in result["candidates"]], ["A", "B"])
        self.assertEqual(find_nearby_hospitals([], 37, 127)["candidates"], [])
        for kwargs in [{"latitude": float("nan"), "longitude": 127}, {"latitude": True, "longitude": 127},
                       {"latitude": 91, "longitude": 127}, {"latitude": 37, "longitude": 127, "candidate_limit": 2, "final_limit": 3},
                       {"latitude": 37, "longitude": 127, "search_radii_km": (50, 20)}]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                find_nearby_hospitals([], **kwargs)

    def test_regions_and_unresolved_override(self):
        self.assertEqual(resolve_region("경기도 성남시 분당구 도로 1"), {"stage1": "경기도", "stage2": "성남시 분당구"})
        self.assertEqual(resolve_region("서울특별시 강남구 도로 1"), {"stage1": "서울특별시", "stage2": "강남구"})
        self.assertIsNone(resolve_region("세종특별자치시 도움로 1"))
        self.assertIsNone(resolve_region("알 수 없는 주소"))
        result = find_nearby_hospitals([base("A", address="주소 미확인")], 37, 127, region_overrides={"A": {"stage1": "서울특별시", "stage2": "강남구"}})
        self.assertEqual(result["regions"], [{"stage1": "서울특별시", "stage2": "강남구"}])

    def test_normalized_input_and_local_530(self):
        rows = {"schema_version": "1.0", "hospitals": [{"hospital_id": "A", "identity_status": "unique", "raw_hospital_records": [base("A")]}]}
        self.assertEqual(find_nearby_hospitals(rows, 37, 127)["candidates"][0]["hospital_id"], "A")
        data = json.loads((Path(__file__).resolve().parents[1] / "hospital_api_nationwide.json").read_text(encoding="utf-8"))
        result = find_nearby_hospitals(data, 37.4024648, 127.1076419, candidate_limit=20, final_limit=5)
        self.assertEqual(result["input_count"], 530)
        self.assertEqual(len(result["candidates"]), 20)
        distances = [h["straight_distance_km"] for h in result["candidates"]]
        self.assertEqual(distances, sorted(distances))


if __name__ == "__main__":
    unittest.main()
