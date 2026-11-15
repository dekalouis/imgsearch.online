from fastapi import APIRouter

from app.api import chat, folders, health, lemonsqueezy_router, search, users

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(folders.router)
api_router.include_router(search.router)
api_router.include_router(chat.router)
api_router.include_router(users.router)
api_router.include_router(lemonsqueezy_router.router)
