from fastapi import APIRouter

from app.api.v1 import auth, excel, health, periods, reports, users, workflow

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(periods.router)
api_router.include_router(workflow.router)
api_router.include_router(reports.router)
api_router.include_router(excel.router)
