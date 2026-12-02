from aiogram import Bot
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ..core.config import config
from .routes import admin, auth, fasting, health, moderator, prayers, profile, statistics
from .weblogin_limits import WebLoginLimits


def create_api_app(bot: Bot) -> FastAPI:
    """Создание FastAPI-приложения, работающего в одном процессе с ботом"""
    app = FastAPI(title="Yashel Tracker API", docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.bot = bot
    app.state.weblogin_limits = WebLoginLimits()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[config.WEB_APP_URL] if config.WEB_APP_URL else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(profile.router, prefix="/api")
    app.include_router(prayers.router, prefix="/api")
    app.include_router(fasting.router, prefix="/api")
    app.include_router(statistics.router, prefix="/api")
    app.include_router(moderator.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")

    return app
