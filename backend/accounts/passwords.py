"""Argon2id with the same settings as the Node API, so hashes work in both directions."""
import argon2

from core.text import well_formed

_hasher = argon2.PasswordHasher(memory_cost=19_456, time_cost=2, parallelism=1)


def hash_password(password: str) -> str:
    return _hasher.hash(well_formed(password))


_TIMING_HASH = hash_password("not-a-real-password-used-for-timing")


def check_password(stored: str | None, password: str) -> bool:
    """Without a stored hash (unknown email) it takes the same time, so the time to answer doesn't
    tell an attacker which emails have an account."""
    try:
        return _hasher.verify(stored or _TIMING_HASH, well_formed(password)) and stored is not None
    except (argon2.exceptions.Argon2Error, argon2.exceptions.InvalidHashError):
        return False
