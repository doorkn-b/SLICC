"""
Cryptographic hashing utilities for evidence verification.
"""

import hashlib
import json
from datetime import datetime
from typing import Any


def hash_content(content: str) -> str:
    """Generate SHA-256 hash of content."""
    return f"sha256:{hashlib.sha256(content.encode('utf-8')).hexdigest()}"


def hash_evidence(
    source_url: str,
    content: str,
    timestamp: datetime,
    extraction_method: str
) -> str:
    """
    Generate a hash for an evidence piece.

    Hash = SHA256(source_url + content + timestamp + extraction_method)
    """
    data = f"{source_url}|{content}|{timestamp.isoformat()}|{extraction_method}"
    return hash_content(data)


def hash_dict(data: dict) -> str:
    """Generate hash of a dictionary (serialized as JSON)."""
    # Sort keys for consistent hashing
    serialized = json.dumps(data, sort_keys=True, default=str)
    return hash_content(serialized)


def hash_file(file_path: str) -> str:
    """Generate SHA-256 hash of a file."""
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return f"sha256:{sha256.hexdigest()}"


def combine_hashes(hashes: list[str]) -> str:
    """Combine multiple hashes into a single root hash."""
    # Extract just the hex part if prefixed with "sha256:"
    hex_hashes = [h.replace("sha256:", "") for h in hashes]
    combined = "".join(sorted(hex_hashes))
    return hash_content(combined)


def verify_hash(content: str, expected_hash: str) -> bool:
    """Verify that content matches expected hash."""
    actual_hash = hash_content(content)
    return actual_hash == expected_hash
