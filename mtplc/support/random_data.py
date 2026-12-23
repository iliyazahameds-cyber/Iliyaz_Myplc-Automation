"""Reproducible randomness for test data.

Tests create unique names and pick dropdown options at random. Using the
global ``random``/``secrets`` modules makes a failure impossible to replay.
All randomness goes through :data:`rng`, which is seeded from
``settings.random_seed`` (``MTPLC_RANDOM_SEED``). The seed is logged at the
start of the session and written to the HTML report metadata, so any run can
be reproduced exactly::

    MTPLC_RANDOM_SEED=123456 python -m pytest tests/mtplc/test_models_add_section.py
"""
from __future__ import annotations

import random
import string

from mtplc.config.settings import settings

rng = random.Random(settings.random_seed)

def unique_suffix(digits: int = 4) -> str:
    low = 10 ** (digits - 1)
    return str(rng.randint(low, 10**digits - 1))


def unique_name(prefix: str, digits: int = 4) -> str:
    """``<prefix>_<n digits>`` — unique enough per run, replayable via the seed."""
    return f"{prefix}_{unique_suffix(digits)}"


def unique_text(length: int = 6) -> str:
    return "".join(rng.choice(string.ascii_uppercase) for _ in range(length))


def pick_index(count: int) -> int:
    if count <= 0:
        raise ValueError("Cannot pick from an empty list.")
    return rng.randrange(count)


class SeededSecrets:
    """Drop-in for the few ``secrets`` functions the tests used, but seeded.

    ``secrets`` is for cryptography; test data must be reproducible instead.
    Tests import ``from mtplc.support.random_data import seeded as secrets``.
    """

    @staticmethod
    def randbelow(upper: int) -> int:
        return rng.randrange(upper)

    @staticmethod
    def token_hex(nbytes: int = 8) -> str:
        return "".join(rng.choice("0123456789abcdef") for _ in range(nbytes * 2))


seeded = SeededSecrets()
