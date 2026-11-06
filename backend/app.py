"""Local simulation API. Cannot construct live transports or load .env."""
import threading
import time
from collections import deque
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from medical_field_definitions import COUNT_FIELDS, SEVERE_FIELDS
from backend.middleware import RequestBodyLimit
from backend.schemas import RecommendationRequest
from backend.service import PRESETS, SimulationService

def create_app(*, request_limit=60):
    app=FastAPI(title="GoldenTime119 가상 데이터 테스트",version="0.1.0")
    app.add_middleware(RequestBodyLimit, max_bytes=16384)
    service=SimulationService()
    arrivals=deque()
    lock=threading.Lock()
    capacity=threading.BoundedSemaphore(4)

    @app.middleware("http")
    async def protections(request: Request, call_next):
        # No IP/GPS logging or retained request bodies. Local-only global quota.
        if request.url.path.startswith("/v1/") and request.method=="POST":
            with lock:
                now=time.monotonic()
                while arrivals and now-arrivals[0]>=60: arrivals.popleft()
                if len(arrivals)>=request_limit:
                    return JSONResponse({"error":{"code":"rate_limit","message":"요청이 많습니다. 잠시 후 다시 시도해주세요."}},status_code=429,headers={"Retry-After":"60","Cache-Control":"no-store"})
                arrivals.append(now)
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, error):
        return JSONResponse({"error":{"code":"invalid_input","message":"위치·의료조건을 확인해주세요. 위치 정확도는 500m 이내, 수신 후 120초 이내여야 합니다."}},
                            status_code=422,headers={"Cache-Control":"no-store"})

    def execute(method, payload):
        if not capacity.acquire(blocking=False):
            return JSONResponse({"error":{"code":"busy","message":"다른 검색을 처리 중입니다. 잠시 후 다시 시도해주세요."}},status_code=429)
        try:
            return method(payload)
        except Exception:
            # Never expose upstream messages, URLs, keys or input values.
            return JSONResponse({"error":{"code":"processing_failed","message":"처리에 실패했습니다. 잠시 후 다시 검색해주세요."}},status_code=500)
        finally:
            capacity.release()

    @app.get("/health")
    def health():
        return {"status":"ok","mode":"simulation","actual_api_requests":0}

    @app.get("/v1/medical-fields")
    def fields():
        resources={key:{"source_field":field,"label":label} for field,(key,label,page) in COUNT_FIELDS.items()
                   if field in ("hvec","hvicc","hvgc","hvoc")}
        return {"resources":resources,"procedures":[{"code":k,"label":v[0]} for k,v in SEVERE_FIELDS.items()],
                "general_inpatient_baseline":{"source_field":"hvs38","label":"일반 입원실 기준 수량"},
                "presets":PRESETS,"is_simulation":True}

    @app.post("/v1/recommendations")
    def recommendations(payload: RecommendationRequest):
        return execute(service.recommend,payload)

    @app.post("/v1/medical-status")
    def medical_status(payload: RecommendationRequest):
        return execute(service.status,payload)

    return app

app=create_app()
