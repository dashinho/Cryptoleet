"""Settings of the `game` process: the same, with its own two HTTP routes."""
from config.settings import *  # noqa: F403

ROOT_URLCONF = "races.game_urls"
MIDDLEWARE = []
