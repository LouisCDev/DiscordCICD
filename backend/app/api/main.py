import logging
import os

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ..config import ApiSettings, StoreSettings
from ..store import Store
from . import auth, routes
from .discord_api import DiscordAPI, DiscordError


def create_app(
    settings: ApiSettings | None = None,
    store: Store | None = None,
    discord_api: DiscordAPI | None = None,
) -> FastAPI:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    app = FastAPI(title="Join Watch API", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings or ApiSettings.from_env()
    app.state.store = store or Store(StoreSettings.from_env())
    app.state.discord = discord_api or DiscordAPI(app.state.settings.bot_token)
    app.include_router(auth.router)
    app.include_router(routes.router)

    @app.exception_handler(DiscordError)
    async def discord_error(_request: Request, error: DiscordError):
        logging.getLogger("api").warning("Discord error %s: %s", error.status, error.message)
        return JSONResponse({"detail": "Discord is unavailable, try again"}, status_code=502)

    return app
