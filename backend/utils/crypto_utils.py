"""
AegisOnboard Crypto Utilities
SHA-256 hashing helpers for audit trail hash chaining.
"""

import hashlib
import json
from datetime import datetime
from typing import Any, Dict


def sha256_hash(data: str) -> str:
    """Compute SHA-256 hash of a string."""
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def hash_event(previous_hash: str, event_data: Dict[str, Any]) -> str:
    """
    Create a hash-chain link: SHA-256(previous_hash + serialized_event_data).
    This ensures any tampering with a previous event breaks the chain.
    """
    # Serialize event data deterministically (sorted keys)
    serialized = json.dumps(event_data, sort_keys=True, default=str)
    combined = f"{previous_hash}:{serialized}"
    return sha256_hash(combined)


def verify_chain(events: list) -> bool:
    """
    Verify the integrity of a hash chain.
    Each event should have 'current_hash' and 'previous_hash' fields.
    Returns True if the chain is intact, False if tampering is detected.
    """
    if not events:
        return True

    for i, event in enumerate(events):
        if i == 0:
            # First event's previous_hash should be the genesis hash
            if event.get("previous_hash") != "0" * 64:
                return False
        else:
            # Each event's previous_hash should match the prior event's current_hash
            if event.get("previous_hash") != events[i - 1].get("current_hash"):
                return False

        # Recompute the hash to verify it matches
        event_data = event.get("event_data", {})
        expected_hash = hash_event(event["previous_hash"], event_data)
        if event.get("current_hash") != expected_hash:
            return False

    return True


def generate_genesis_hash() -> str:
    """Generate the genesis (initial) hash for a new audit chain."""
    return "0" * 64


def generate_session_token() -> str:
    """Generate a unique session token using timestamp + random hash."""
    import uuid
    raw = f"{datetime.utcnow().isoformat()}:{uuid.uuid4().hex}"
    return sha256_hash(raw)[:32]
