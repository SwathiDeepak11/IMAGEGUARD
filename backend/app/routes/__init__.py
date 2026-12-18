from fastapi import APIRouter

from . import analysis, demo, files, health, history

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(analysis.router)
api_router.include_router(history.router)
api_router.include_router(files.router)
api_router.include_router(demo.router)
