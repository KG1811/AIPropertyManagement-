"""HTTP API client for Streamlit dashboard communicating with FastAPI backend."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

import httpx
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")


def _headers() -> Dict[str, str]:
    token = st.session_state.get("access_token")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def api_login(email: str, password: str) -> Dict[str, Any]:
    resp = httpx.post(
        f"{API_BASE_URL}/api/v1/auth/login",
        json={"email": email, "password": password},
        timeout=10.0,
    )
    resp.raise_for_status()
    return resp.json()


def api_get(path: str, params: Optional[Dict[str, Any]] = None) -> Any:
    resp = httpx.get(
        f"{API_BASE_URL}{path}",
        headers=_headers(),
        params=params,
        timeout=15.0,
    )
    resp.raise_for_status()
    return resp.json()


def api_post(path: str, json_body: Optional[Dict[str, Any]] = None) -> Any:
    resp = httpx.post(
        f"{API_BASE_URL}{path}",
        headers=_headers(),
        json=json_body or {},
        timeout=20.0,
    )
    resp.raise_for_status()
    return resp.json()


def api_put(path: str, json_body: Dict[str, Any]) -> Any:
    resp = httpx.put(
        f"{API_BASE_URL}{path}",
        headers=_headers(),
        json=json_body,
        timeout=15.0,
    )
    resp.raise_for_status()
    return resp.json()


def api_upload_file(path: str, filename: str, content: bytes, content_type: str) -> Any:
    resp = httpx.post(
        f"{API_BASE_URL}{path}",
        headers=_headers(),
        files={"file": (filename, content, content_type)},
        timeout=30.0,
    )
    resp.raise_for_status()
    return resp.json()
