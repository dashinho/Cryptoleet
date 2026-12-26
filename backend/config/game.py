"""The `game` process: python -m config.game"""
import asyncio
import os

import django

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.game_settings")
    django.setup()

    from races.server import serve  # after setup: it imports models

    asyncio.run(serve())
