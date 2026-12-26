#!/bin/sh
# The `game` process. One only, ever: rooms live in its memory, and a second one would take its
# judge results and abort its races at startup.
exec python -m config.game
