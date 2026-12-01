"""Seeded random streams that can be recreated from immutable scene state."""

from dataclasses import dataclass
from hashlib import blake2b
from random import Random

import numpy as np

type RandomKey = str | int
_SEED_BYTES = 16


@dataclass(frozen=True)
class RandomSource:
    """Derive independent streams from one seed and stable scene keys."""

    seed: int = 0

    def seed_for(self, *keys: RandomKey) -> int:
        """Derive a stable integer seed without Python's randomized hash."""
        digest = blake2b(digest_size=_SEED_BYTES, person=b"ascii-animation")
        for key in (self.seed, *keys):
            tag = b"s" if isinstance(key, str) else b"i"
            data = str(key).encode()
            digest.update(tag)
            digest.update(len(data).to_bytes(8, "big"))
            digest.update(data)
        return int.from_bytes(digest.digest(), "big")

    def branch(self, *keys: RandomKey) -> RandomSource:
        """Give a subsystem an immutable source with its own namespace."""
        return RandomSource(self.seed_for(*keys))

    def stream(self, *keys: RandomKey) -> Random:
        """Create a fresh standard-library generator for this seed and key."""
        return Random(self.seed_for(*keys))

    def numpy(self, *keys: RandomKey) -> np.random.Generator:
        """Create a fresh NumPy generator for vectorized sampling."""
        return np.random.default_rng(self.seed_for(*keys))
