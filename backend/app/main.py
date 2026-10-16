from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis import Redis
from sqlalchemy import text

from .analytics_api import router as analytics_router
from .api import router
from .campaign_intelligence_api import router as campaign_intelligence_router
from .community_classification_api import router as community_classification_router
from .config import get_settings, validate_security_settings
from .core_api import router as core_router
from .constructive_api import router as constructive_router
from .constructive_settlements import router as constructive_settlements_router
from .constructive_economics import router as constructive_economics_router
from .customer_product import router as customer_product_router
from .db import engine
from .dialog_triage_api import router as dialog_triage_router
from .human_writing_api import router as human_writing_router
from .lead_intelligence_api import router as intelligence_router
from .service_control_api import router as service_control_router
from .support_api import router as support_router
from .source_registry_api import router as source_registry_router
from .telegram_api import router as telegram_router
from .yacht_booking_api import router as yacht_booking_router

app = FastAPI(
    title="Lead Hunter OS API", version="0.1.0", description="Multi-tenant campaign operations API"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def enforce_product_route_scope(request: Request, call_next):
    path = request.url.path
    max_webhook = request.method == "POST" and path == "/api/constructive/asmet/max/webhook"
    yacht_external = (
        path.startswith("/api/yacht-booking/public/")
        or path.startswith("/api/yacht-booking/captain/actions/")
    )
    if yacht_external:
        return await call_next(request)
    if path.startswith("/api/") and not path.startswith("/api/auth/") and not max_webhook:
        expected_product = "constructive" if (
            path.startswith("/api/constructive/") or path.startswith("/api/yacht-booking/admin/")
        ) else "scout"
        request_product = request.headers.get("x-auth-product", "").strip().lower()
        deployed = get_settings().app_env.strip().lower() in {"production", "prod", "staging"}
        if (request_product and request_product != expected_product) or (deployed and request_product != expected_product):
            return JSONResponse({"detail": "Route not found"}, status_code=404, headers={"Cache-Control": "no-store"})
    return await call_next(request)


app.include_router(router)
app.include_router(telegram_router)
app.include_router(intelligence_router)
app.include_router(campaign_intelligence_router)
app.include_router(dialog_triage_router)
app.include_router(analytics_router)
app.include_router(community_classification_router)
app.include_router(human_writing_router)
app.include_router(service_control_router)
app.include_router(customer_product_router)
app.include_router(support_router)
app.include_router(source_registry_router)
app.include_router(constructive_router)
app.include_router(constructive_settlements_router)
app.include_router(constructive_economics_router)
app.include_router(core_router)
app.include_router(yacht_booking_router)


@app.on_event("startup")
def startup() -> None:
    validate_security_settings(get_settings())


@app.get("/health")
def health():
    return {"status": "ok", "service": "backend"}


@app.get("/ready")
def ready():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    try:
        Redis.from_url(get_settings().redis_url).ping()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Queue unavailable") from exc
    return {"status": "ready", "database": "ok", "queue": "redis-ready"}


@app.get("/metrics")
def metrics():
    return {
        "service": "lead-hunter-api",
        "metrics": {
            "queue_backend": "postgres+redis",
            "publication_mode": get_settings().publication_mode,
        },
    }
