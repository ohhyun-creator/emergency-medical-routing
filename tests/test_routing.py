import importlib
import json
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from kakao_client import KakaoClient
from recommendation import analyze_hospitals, check_hospital

PATIENT = {"latitude": 37.4, "longitude": 127.1,
           "needs_icu": False, "needs_surgery": False}
HOSPITAL = {"name": "테스트", "latitude": 37.5, "longitude": 127.2,
            "emergency_beds": 3, "icu_beds": 2, "surgery_available": True}


@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Offline tests must not use the network")
    monkeypatch.setattr(requests.sessions.Session, "request", forbidden)


def response(payload):
    result = Mock()
    result.json.return_value = payload
    return result


def test_success_and_request_contract():
    get = Mock(return_value=response({"routes": [
        {"result_code": 0, "summary": {"distance": 2400, "duration": 180}}]}))
    result = KakaoClient("fake-key", get).get_travel_time(PATIENT, HOSPITAL)
    assert result == {"distance_km": 2.4, "duration_min": 3}
    kwargs = get.call_args.kwargs
    assert kwargs["params"] == {"origin": "127.1,37.4", "destination": "127.2,37.5",
                                "priority": "RECOMMEND"}
    assert kwargs["timeout"] == 15
    assert kwargs["headers"]["Authorization"] == "KakaoAK fake-key"


@pytest.mark.parametrize("error", [requests.Timeout, requests.ConnectionError])
def test_network_failure(error):
    get = Mock(side_effect=error("simulated"))
    assert KakaoClient("fake-key", get).get_travel_time(PATIENT, HOSPITAL) is None


def test_http_failure():
    resp = response({})
    resp.raise_for_status.side_effect = requests.HTTPError("401")
    assert KakaoClient("fake-key", Mock(return_value=resp)).get_travel_time(PATIENT, HOSPITAL) is None
    resp.json.assert_not_called()


@pytest.mark.parametrize("payload", [
    None, {}, {"routes": []}, {"routes": None}, {"routes": [None]},
    {"routes": [{"result_code": 1}]},
    {"routes": [{"result_code": 0, "summary": None}]},
    *[{"routes": [{"result_code": 0, "summary": {"distance": 10, "duration": v}}]}
      for v in [None, "60", -1, True, float("nan"), float("inf")]],
])
def test_malformed_or_failed_route(payload):
    assert KakaoClient("fake-key", Mock(return_value=response(payload))).get_travel_time(PATIENT, HOSPITAL) is None


def test_invalid_json():
    resp = response(None)
    resp.json.side_effect = ValueError("invalid json")
    assert KakaoClient("fake-key", Mock(return_value=resp)).get_travel_time(PATIENT, HOSPITAL) is None


@pytest.mark.parametrize("value", [None, 0, -1, "3", True, 1.5])
@pytest.mark.parametrize("field", ["emergency_beds", "icu_beds"])
def test_unknown_or_insufficient_beds(value, field):
    hospital = {**HOSPITAL, field: value}
    assert check_hospital(hospital, {**PATIENT, "needs_icu": True})


@pytest.mark.parametrize("field", ["emergency_beds", "icu_beds"])
def test_missing_beds(field):
    hospital = HOSPITAL.copy()
    del hospital[field]
    assert check_hospital(hospital, {**PATIENT, "needs_icu": True})


def test_optional_icu_and_surgery():
    hospital = {**HOSPITAL, "icu_beds": None, "surgery_available": None}
    assert check_hospital(hospital, PATIENT) == []
    assert check_hospital(hospital, {**PATIENT, "needs_surgery": True})


@pytest.mark.parametrize("patch", [{"latitude": None}, {"longitude": 181}, {"latitude": "37"}, {"latitude": True}])
def test_invalid_coordinates_do_not_call_api(patch):
    get = Mock()
    assert KakaoClient("fake-key", get).get_travel_time(PATIENT, {**HOSPITAL, **patch}) is None
    get.assert_not_called()


def test_ranking_filters_conditions_and_failed_routes():
    hospitals = [{**HOSPITAL, "name": n} for n in ["slow", "fast", "failed", "no-bed"]]
    hospitals[-1]["emergency_beds"] = 0
    times = {"slow": 10, "fast": 2, "failed": None, "no-bed": 1}

    def route(patient, hospital):
        minutes = times[hospital["name"]]
        return None if minutes is None else {"duration_min": minutes, "distance_km": 3}

    analyses, ranked = analyze_hospitals(hospitals, PATIENT, route)
    assert len(analyses) == 4
    assert [h["name"] for h in ranked] == ["fast", "slow"]


@pytest.mark.parametrize("hospitals", [[], [{**HOSPITAL, "emergency_beds": None}]])
def test_zero_candidates(hospitals):
    assert analyze_hospitals(hospitals, PATIENT, lambda *args: None)[1] == []


def test_existing_three_hospitals_regression():
    hospitals = json.loads(Path("hospitals.json").read_text(encoding="utf-8"))
    assert len(hospitals) == 3
    _, ranked = analyze_hospitals(hospitals, PATIENT,
                                 lambda p, h: {"duration_min": 5, "distance_km": 2})
    assert [h["name"] for h in ranked] == [hospitals[0]["name"], hospitals[2]["name"]]


def test_demo_import_without_key_or_network(monkeypatch):
    monkeypatch.delenv("KAKAO_REST_API_KEY", raising=False)
    importlib.reload(importlib.import_module("test_kakao"))


def test_missing_api_key():
    with pytest.raises(ValueError):
        KakaoClient(None)

def test_manual_demo_output(monkeypatch, capsys):
    import sys
    import test_kakao
    monkeypatch.setattr(sys, "argv", ["test_kakao.py"])
    monkeypatch.setenv("KAKAO_REST_API_KEY", "fake-key")
    monkeypatch.setattr(test_kakao.KakaoClient, "get_travel_time",
                        lambda *args: {"distance_km": 2, "duration_min": 5})
    monkeypatch.setattr(test_kakao.time, "sleep", lambda _: None)
    test_kakao.main()
    output = capsys.readouterr().out
    assert "1순위: A병원" in output
    assert "2순위: C병원" in output
    assert "B병원" in output
    assert "실제 환자 수용 가능 여부는 의료기관 확인이 필요합니다." in output
