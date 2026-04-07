"""
Evidence bundle download endpoints.
"""

from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
import structlog

from backend.utils.hasher import hash_file

logger = structlog.get_logger()
router = APIRouter()

# In-memory bundle registry for MVP
bundle_registry: dict[str, dict] = {}


@router.get("/bundle/{bundle_id}")
async def get_bundle_info(bundle_id: str):
    """
    Get information about an evidence bundle.
    """
    if bundle_id not in bundle_registry:
        raise HTTPException(status_code=404, detail="Bundle not found")

    return bundle_registry[bundle_id]


@router.get("/bundle/{bundle_id}/download")
async def download_bundle(bundle_id: str):
    """
    Download an evidence bundle as a ZIP file.
    """
    if bundle_id not in bundle_registry:
        raise HTTPException(status_code=404, detail="Bundle not found")

    bundle = bundle_registry[bundle_id]
    file_path = bundle.get("file_path")

    if not file_path:
        raise HTTPException(status_code=404, detail="Bundle file not available")

    return FileResponse(
        file_path,
        media_type="application/zip",
        filename=f"{bundle_id}.zip"
    )


@router.get("/bundle/{bundle_id}/manifest")
async def get_bundle_manifest(bundle_id: str):
    """
    Get the manifest (file listing with hashes) for a bundle.
    """
    if bundle_id not in bundle_registry:
        raise HTTPException(status_code=404, detail="Bundle not found")

    return bundle_registry[bundle_id].get("manifest", {})


@router.get("/bundle/{bundle_id}/verify")
async def verify_bundle(bundle_id: str):
    """
    Verify manifest hashes against files on disk.
    """
    if bundle_id not in bundle_registry:
        raise HTTPException(status_code=404, detail="Bundle not found")

    bundle = bundle_registry[bundle_id]
    manifest = bundle.get("manifest", {})
    file_path = bundle.get("file_path")
    if not file_path:
        raise HTTPException(status_code=404, detail="Bundle file not available")

    bundle_dir = Path(file_path).with_suffix("")
    if not bundle_dir.exists():
        raise HTTPException(status_code=404, detail="Bundle directory not found")

    verification = []
    valid = True
    for entry in manifest.get("files", []):
        relative_path = entry.get("path")
        expected_hash = entry.get("sha256")
        target = bundle_dir / relative_path
        exists = target.exists()
        actual_hash = hash_file(str(target)) if exists else None
        matches = exists and (actual_hash == expected_hash)
        if not matches:
            valid = False
        verification.append(
            {
                "path": relative_path,
                "exists": exists,
                "expected_sha256": expected_hash,
                "actual_sha256": actual_hash,
                "matches": matches,
            }
        )

    return {
        "bundle_id": bundle_id,
        "manifest_root_hash": manifest.get("root_hash"),
        "all_files_valid": valid,
        "file_checks": verification,
    }


def register_bundle(bundle_id: str, bundle_data: dict):
    """Register a new bundle (internal helper)."""
    bundle_registry[bundle_id] = bundle_data
