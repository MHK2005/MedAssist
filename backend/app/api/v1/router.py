"""Version 1 API router. Keep the include order alphabetical."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    appointments,
    assistant,
    auth,
    consultations,
    diagnosis,
    doctors,
    health,
    notifications,
    records,
)

api_router = APIRouter()
api_router.include_router(admin.router)
api_router.include_router(appointments.router)
api_router.include_router(assistant.router)
api_router.include_router(auth.router)
api_router.include_router(consultations.router)
api_router.include_router(diagnosis.router)
api_router.include_router(doctors.router)
api_router.include_router(health.router)
api_router.include_router(notifications.router)
api_router.include_router(records.router)
