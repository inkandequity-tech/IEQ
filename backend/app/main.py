from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.registry import service_registry
from app.db.database import init_db
from app.api import gateway, services, capabilities, activity, health, jobs, documents, rag, agents, models


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await service_registry.startup()
    yield
    await service_registry.shutdown()


app = FastAPI(
    title="IEQ Command Center",
    version="0.1.0",
    docs_url="/ieq/docs",
    redoc_url=None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# All client-facing routes use /ieq prefix
app.include_router(health.router,        prefix="/ieq")
app.include_router(services.router,      prefix="/ieq")
app.include_router(capabilities.router,  prefix="/ieq")
app.include_router(activity.router,      prefix="/ieq")
app.include_router(jobs.router,          prefix="/ieq")
app.include_router(documents.router,     prefix="/ieq")
app.include_router(rag.router,           prefix="/ieq")
app.include_router(agents.router,        prefix="/ieq")
app.include_router(models.router_api,    prefix="/ieq")
app.include_router(gateway.router,       prefix="/ieq")
