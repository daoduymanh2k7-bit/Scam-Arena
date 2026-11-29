from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api import arena_routes, auth_routes, rasa_review_routes, voice_routes
from app.api import practice_routes
from app.api import phone_apps_routes, inbox_routes, user_admin_routes, data_review_routes, service_status_routes
from app.database import close_database, initialize_database
from app.scenario_visualizer import generate_scenario_map

ROOT = Path(__file__).resolve().parents[2]
STATIC_DIR = ROOT / "frontend" / "static"


async def _warm_speech() -> None:
    from app.voice.transcription import warmup_speech

    try:
        await asyncio.to_thread(warmup_speech)
    except Exception:
        logging.getLogger(__name__).exception("Speech model preload failed; a later request may retry")


async def _warm_voice() -> None:
    try:
        from app.voice.synthesis import prewarm_audio
        await asyncio.to_thread(prewarm_audio)
    except Exception:
        logging.getLogger(__name__).warning('TTS prewarm unavailable; normal synthesis will retry later')


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    generate_scenario_map()
    warmup = asyncio.create_task(_warm_speech())
    voice_warmup=asyncio.create_task(_warm_voice())
    from app.arena.semantic_cache import warmup as warm_semantic
    semantic_warmup=asyncio.create_task(asyncio.to_thread(warm_semantic))
    from app.arena.line_judge import worker as review_worker
    reply_judge=asyncio.create_task(review_worker())
    try:
        yield
    finally:
        reply_judge.cancel()
        with suppress(asyncio.CancelledError):
            await reply_judge
        from app.arena.conversation_memory import stop_worker
        await asyncio.to_thread(stop_worker)
        warmup.cancel()
        with suppress(asyncio.CancelledError):
            await warmup
        voice_warmup.cancel()
        with suppress(asyncio.CancelledError):
            await voice_warmup
        semantic_warmup.cancel()
        with suppress(asyncio.CancelledError):
            await semantic_warmup
        close_database()


app = FastAPI(title="Scam Arena", version="0.1.0", lifespan=lifespan)
app.include_router(arena_routes.router)
app.include_router(auth_routes.router)
app.include_router(rasa_review_routes.router)
app.include_router(voice_routes.router)
app.include_router(practice_routes.router)
app.include_router(inbox_routes.router)
app.include_router(phone_apps_routes.router)
app.include_router(user_admin_routes.router)
app.include_router(data_review_routes.router)
app.include_router(service_status_routes.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
