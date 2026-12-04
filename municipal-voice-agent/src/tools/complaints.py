from __future__ import annotations

import logging
import os
import re
import uuid

import httpx

logger = logging.getLogger("municipal.tools")


def _backend_url() -> str:
    return os.getenv("BACKEND_API_URL", "https://civicvox-2b8s.onrender.com").rstrip("/")


def _timeout() -> float:
    try:
        return float(os.getenv("BACKEND_API_TIMEOUT_SECONDS", "10"))
    except ValueError:
        return 10.0


async def register_complaint(
    *,
    confirmed: bool,
    category: str,
    description: str,
    location: str,
    landmark: str,
    preferred_language: str = "English",
    citizen_name: str | None = None,
    citizen_phone: str | None = None,
) -> dict:
    """Call the FastAPI backend only after explicit citizen confirmation."""
    if not confirmed:
        return {
            "success": False,
            "error": "confirmation_required",
            "detail": "Complaint was not registered because the citizen did not confirm.",
        }

    payload = {
        "category": category,
        "description": description,
        "location": location,
        "landmark": landmark,
        "preferred_language": preferred_language,
        "citizen_name": citizen_name,
        "citizen_phone": citizen_phone,
    }
    headers = {"Idempotency-Key": str(uuid.uuid4())}

    try:
        async with httpx.AsyncClient(timeout=_timeout()) as client:
            response = await client.post(
                f"{_backend_url()}/api/v1/complaints",
                json=payload,
                headers=headers,
            )
    except httpx.TimeoutException:
        logger.warning("Complaint registration timed out")
        return {
            "success": False,
            "error": "timeout",
            "detail": "The complaint service did not respond before the timeout.",
        }
    except httpx.RequestError as exc:
        logger.warning("Complaint registration request failed: %s", type(exc).__name__)
        return {
            "success": False,
            "error": "unavailable",
            "detail": "The complaint service is currently unavailable.",
        }

    if response.status_code in (200, 201):
        data = response.json()
        return {
            "success": True,
            "complaint_id": data.get("complaint_id"),
            "status": data.get("status"),
            "idempotent_replay": response.headers.get("X-Idempotent-Replay") == "true",
        }

    try:
        data = response.json()
    except ValueError:
        data = {"detail": "The complaint service returned an invalid response."}
    logger.warning(
        "Complaint registration rejected: status=%s error=%s",
        response.status_code,
        data,
    )
    return {
        "success": False,
        "error": data.get("error", "backend_error")
        if isinstance(data, dict)
        else "backend_error",
        "detail": data.get("detail") if isinstance(data, dict) else str(data),
        "existing_complaint_id": data.get("existing_complaint_id")
        if isinstance(data, dict)
        else None,
    }


async def check_complaint_status(*, complaint_id: str) -> dict:
    """Fetch a complaint status from FastAPI; never return an invented status."""
    normalized = re.sub(r"\s+", "", complaint_id).upper()

    try:
        async with httpx.AsyncClient(timeout=_timeout()) as client:
            response = await client.get(
                f"{_backend_url()}/api/v1/complaints/{normalized}"
            )
    except httpx.TimeoutException:
        return {
            "success": False,
            "error": "timeout",
            "detail": "The complaint service did not respond before the timeout.",
        }
    except httpx.RequestError as exc:
        logger.warning("Complaint status request failed: %s", type(exc).__name__)
        return {
            "success": False,
            "error": "unavailable",
            "detail": "The complaint service is currently unavailable.",
        }

    if response.status_code == 200:
        data = response.json()
        return {
            "success": True,
            "complaint_id": data.get("complaint_id"),
            "status": data.get("status"),
            "category": data.get("category"),
            "updated_at": data.get("updated_at"),
        }

    if response.status_code == 404:
        return {
            "success": False,
            "error": "complaint_not_found",
            "detail": "No complaint was found with that ID.",
        }
    return {
        "success": False,
        "error": "backend_error",
        "detail": "The complaint status could not be retrieved.",
    }
