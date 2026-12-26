"""The `game` process: WebSockets, rooms and the judge's results, all in one event loop."""
import asyncio
import logging
import signal
import sys
from pathlib import Path

import uvicorn
from channels.routing import ProtocolTypeRouter
from django.core.asgi import get_asgi_application

from config import env
from core.metrics import start_process_metrics
from judging.client import RedisJudge
from races.consumers import LoggedInOnly, PlayerConsumer
from races.engine.clock import Clock
from races.engine.manager import RoomManager
from races.engine.ports import GameConfig
from races.store import DjangoStore, abort_unfinished_matches, close_pool, in_thread

log = logging.getLogger("game")

HEARTBEAT_SECONDS = 30  # finds connections that died without closing, e.g. a sleeping laptop


def game_config() -> GameConfig:
    return GameConfig(
        languages=env.items("LANGUAGES", "python3,cpp17"),
        race_duration_ms=env.integer("RACE_DURATION_S", 900) * 1000,
        countdown_ms=env.integer("COUNTDOWN_MS", 3000, minimum=0),
        grace_ms=env.integer("GRACE_MS", 30_000, minimum=0),
        judging_cap_ms=env.integer("JUDGING_CAP_MS", 60_000, minimum=0),
        penalty_ms=env.integer("PENALTY_MS", 20_000, minimum=0),
        max_players=env.integer("MAX_PLAYERS", 8, minimum=2),
        max_code_bytes=env.integer("MAX_CODE_BYTES", 65_536),
        submit_cooldown_ms=env.integer("SUBMIT_COOLDOWN_MS", 3000, minimum=0),
        run_cooldown_ms=env.integer("RUN_COOLDOWN_MS", 2000, minimum=0),
        problem_min_games=env.integer("PROBLEM_MIN_GAMES", 10, minimum=0),
        start_rating=env.integer("START_RATING", 1200, minimum=0),
    )


class Server(uvicorn.Server):
    """Tells the players before uvicorn closes their connections."""

    def __init__(self, config: uvicorn.Config, manager: RoomManager):
        super().__init__(config)
        self.manager = manager

    async def shutdown(self, sockets=None):
        log.info("shutting down")
        writers = [player.writer for player in self.manager.sockets.values()]
        await self.manager.shutdown()
        if writers:
            await asyncio.wait(writers, timeout=2)  # until the last messages are really sent
        await super().shutdown(sockets)


async def serve() -> None:
    # uvicorn repeats the signal once it has stopped; that must not look like a crash.
    for stop in (signal.SIGTERM, signal.SIGINT):
        signal.signal(stop, lambda *_: sys.exit(0))
    start_process_metrics("cryptoleet_game")
    config = game_config()
    bank = Path(env.text("BANK_DIR"))
    if aborted := await in_thread(abort_unfinished_matches):
        log.warning("aborted matches left open by the previous run", extra={"fields": {"aborted": aborted}})

    judge = RedisJudge(env.text("REDIS_URL", "redis://localhost:6379"))
    manager = RoomManager(config, DjangoStore(config, bank), judge, Clock())
    await judge.start()

    django = get_asgi_application()

    async def http(scope, receive, send):
        await django(scope | {"manager": manager}, receive, send)  # for races/game_urls.py

    app = ProtocolTypeRouter({"http": http, "websocket": LoggedInOnly(PlayerConsumer.as_asgi(manager=manager))})
    server = Server(
        uvicorn.Config(
            app,
            host=env.text("HOST", "0.0.0.0"),
            port=env.integer("PORT", 8080),
            log_config=None,
            log_level="warning",
            access_log=False,
            lifespan="off",
            timeout_graceful_shutdown=5,
            ws_ping_interval=HEARTBEAT_SECONDS,
            ws_ping_timeout=HEARTBEAT_SECONDS,
            ws_per_message_deflate=False,
            # Room for the longest code after JSON escaping, plus the other fields.
            ws_max_size=config.max_code_bytes * 2 + 16_384,
        ),
        manager,
    )
    log.info("game server listening", extra={"fields": {"port": server.config.port}})
    try:
        await server.serve()
    finally:
        await judge.close()
        close_pool()
