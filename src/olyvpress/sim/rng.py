"""Deterministic SHA-256 RNG seed derivation for independent streams."""

import hashlib


def derive_seed(master_seed: int, component: str) -> int:
    """Derive a deterministic integer seed for a named simulation component."""
    digest = hashlib.sha256(f"{master_seed}:{component}".encode()).digest()
    return int.from_bytes(digest, "big")
