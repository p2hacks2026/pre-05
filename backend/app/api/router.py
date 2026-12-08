from fastapi import APIRouter

from app.api import audio, health

router = APIRouter()
router.include_router(health.router)
router.include_router(audio.router)
