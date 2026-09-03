"""FastAPI app entrypoint: mounts routers + startup/shutdown wiring."""
import asyncio
from fastapi import FastAPI, APIRouter
from starlette.middleware.cors import CORSMiddleware

from core import client, logger, CORS_ORIGINS
from seed import run_startup_seed_and_migrations
from routers.auth import router as auth_router
from routers.settings import router as settings_router
from routers.projects import router as projects_router, health_check_loop
from routers.concursos import router as concursos_router, concursos_reminder_loop
from routers.ai import router as ai_router


app = FastAPI(title="Project Vault API")

api_router = APIRouter(prefix="/api")


@api_router.get("/")
async def root():
    return {"message": "Project Vault API", "ok": True}


# Mount feature routers under /api
api_router.include_router(auth_router)
api_router.include_router(settings_router)
api_router.include_router(projects_router)
api_router.include_router(concursos_router)
api_router.include_router(ai_router)

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=False,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    await run_startup_seed_and_migrations()
    asyncio.create_task(health_check_loop())
    asyncio.create_task(concursos_reminder_loop())
    logger.info("background loops started")


@app.on_event("shutdown")
async def shutdown():
    client.close()
