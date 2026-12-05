from fastapi import APIRouter

from app.api.v1.dashboard import router as dashboard_router

api_router = APIRouter()
api_router.include_router(dashboard_router, prefix="/dashboard", tags=["dashboard"])
