"""Offline adapters only. Reuses the existing national orchestration and classifiers."""
import copy
from datetime import datetime, timezone
from hospital_recommendation import PatientRequirements, classify_hospital
from medical_field_definitions import SEVERE_FIELDS, SEVERE_MESSAGE_FIELDS
from nationwide_recommendation import NationwideRecommender, SearchLimits, recommend_for_location
from nearby_medical_data import build_nearby_medical_data
from kakao_eta import KakaoEtaClient
from regional_query_cache import RegionalQueryCache
from simulation_recommendations import REFERENCE_TIME, SyntheticMedicalClient, simulation_fixture

PRESETS = [
    {"id":"bundang","label":"성남 분당 · 가상 병원","latitude":37.4,"longitude":127.1},
    {"id":"seoul","label":"서울 종로 · 가상 병원","latitude":37.5665,"longitude":126.978},
    {"id":"chuncheon","label":"춘천 · 가상 병원","latitude":37.8813,"longitude":127.7298},
    {"id":"busan","label":"부산 연제 · 가상 병원","latitude":35.1796,"longitude":129.0756},
]

class SimulationService:
    def __init__(self):
        original = simulation_fixture()
        self.fixture = {"hospitals":[],"resources":[],"severe":[],"durations":{},"failed_routes":set()}
        for city in PRESETS:
            for index, base in enumerate(original["hospitals"]):
                old = base["hpid"]
                hpid = old if city["id"]=="bundang" else old.replace("SIM_", "SIM_"+city["id"].upper()+"_")
                hospital = copy.deepcopy(base)
                hospital.update(hpid=hpid, wgs84Lat=str(city["latitude"]+index*.001),
                                wgs84Lon=str(city["longitude"]+(index%3)*.001))
                hospital["dutyName"] = city["label"].split(" ·")[0]+" "+base["dutyName"]
                hospital["dutyAddr"] = {"bundang":"경기도 성남시 분당구", "seoul":"서울특별시 종로구",
                    "chuncheon":"강원특별자치도 춘천시", "busan":"부산광역시 연제구"}[city["id"]]+" 가상로"
                resources = {**original["resources"][index], "hpid":hpid}
                severe = {**original["severe"][index], "hpid":hpid}
                # Model missing source timestamps explicitly, even when the report says Y.
                severe.pop("_simulated_source_updated_at", None)
                for n, code in enumerate(SEVERE_FIELDS):
                    severe.setdefault(code, ("Y","N","정보미제공")[(n+index)%3])
                    if code+"Msg" in SEVERE_MESSAGE_FIELDS:
                        severe.setdefault(code+"Msg","가상 조건: 상세 확인 필요")
                self.fixture["hospitals"].append(hospital)
                self.fixture["resources"].append(resources)
                self.fixture["severe"].append(severe)
                self.fixture["durations"][hpid] = original["durations"][old]
                if old in original["failed_routes"]:
                    self.fixture["failed_routes"].add(hpid)
        f=self.fixture
        self.medical = SyntheticMedicalClient(f["hospitals"],f["resources"],f["severe"])
        self.cache = RegionalQueryCache(self.medical)
        self.lookup = {(float(h["wgs84Lon"]),float(h["wgs84Lat"])):h["hpid"] for h in f["hospitals"]}
        self.limits = SearchLimits(max_medical_requests=16, max_eta_requests=40)

    def eta_client(self, delayed):
        def transport(url, params, timeout):
            hpid=self.lookup[tuple(float(n) for n in params["destination"].split(","))]
            if hpid in self.fixture["failed_routes"]:
                raise OSError("Synthetic unavailable route")
            duration=self.fixture["durations"][hpid]
            if delayed and hpid.endswith("_F"):
                duration=1800
            return {"routes":[{"result_code":0,"summary":{"duration":duration,"distance":duration*6}}]}
        client=KakaoEtaClient(transport,clock=lambda:REFERENCE_TIME)
        client.mode="mock_kakao_response"
        return client

    def recommend(self, request):
        service=NationwideRecommender(self.fixture["hospitals"],medical_client=self.medical,
            eta_client=self.eta_client(request.traffic_delay),cache=self.cache,limits=self.limits,
            clock=lambda:REFERENCE_TIME,simulation=True)
        args=request.engine_input()
        latitude,longitude=args.pop("latitude"),args.pop("longitude")
        result=recommend_for_location(latitude,longitude,service=service,**args)
        result["data_context"].update(reference_time_utc=REFERENCE_TIME.isoformat(),
            description="가상 병원·가상 의료정보·고정 시나리오 자동차 ETA. 실제 경로가 아닙니다.",
            actual_api_requests=0)
        result["response_at_utc"]=datetime.now(timezone.utc).isoformat()
        return result

    def status(self, request):
        session=self.cache.new_session(self.limits.max_medical_requests)
        nearby=build_nearby_medical_data(self.fixture["hospitals"],request.latitude,request.longitude,
            client=session,search_radii_km=(20,50,100),candidate_limit=20,final_limit=5,now=REFERENCE_TIME)
        patient=PatientRequirements.from_dict(request.engine_input())
        hospitals=[classify_hospital(h,patient,now=REFERENCE_TIME,simulation=True,data_mode="synthetic")
                   for h in nearby["candidates"]]
        return {"schema_version":"medical-status-1.0","is_simulation":True,"hospitals":hospitals,
                "timing":nearby["timing"],"eta_requests":0,"medical_requests":session.requests,
                "acceptance_status":"not_assessed","reference_time_utc":REFERENCE_TIME.isoformat()}
