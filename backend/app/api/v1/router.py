"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1 import audio, health, jobs, reports

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(audio.router)
api_v1_router.include_router(jobs.router)
api_v1_router.include_router(reports.router)
