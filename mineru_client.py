"""
MinerU Cloud API client.

Supports two workflows:
  1. Parse a publicly accessible PDF URL.
  2. Upload a local PDF file, then parse it.

API reference: https://mineru.net/apiManage/docs
"""

import os
import time
import requests

API_BASE = "https://mineru.net/api/v4"
API_KEY = os.environ.get(
    "MINERU_API_KEY",
    "eyJ0eXBlIjoiSldUIiwiYWxnIjoiSFM1MTIifQ.eyJqdGkiOiI3NDQwMDYwMSIsInJvbCI6IlJPTEVfUkVHSVNURVIiLCJpc3MiOiJPcGVuWExhYiIsImlhdCI6MTc3ODMwMTg4MywiY2xpZW50SWQiOiJsa3pkeDU3bnZ5MjJqa3BxOXgydyIsInBob25lIjoiIiwib3BlbklkIjpudWxsLCJ1dWlkIjoiZTQ0NzAzYjktODFlOS00Zjg0LWI0YzYtOTgwMjU0ODJmNzEwIiwiZW1haWwiOiIiLCJleHAiOjE3ODYwNzc4ODN9.ohZ1fr_g2q-FGpfNt2VNydOOZ-ejfgoFTxxAGnov04vOMYlnPjWgCvFFn8y8qYV6OPwdUNTb0qoBfMPnxWHJ-Q",
)

POLL_INTERVAL = 5  # seconds between status checks
MAX_POLL_TIME = 600  # 10 minutes max wait


def _headers():
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {API_KEY}",
    }


def _check_response(resp, context="API call"):
    """Raise on HTTP or API-level errors."""
    resp.raise_for_status()
    body = resp.json()
    if body.get("code") != 0:
        raise RuntimeError(f"{context} failed: {body.get('msg', body)}")
    return body


# ── Workflow 1: Parse a public URL ──────────────────────────────────────────


def submit_url_task(pdf_url: str) -> str:
    """Submit a single URL for parsing. Returns task_id."""
    resp = requests.post(
        f"{API_BASE}/extract/task",
        headers=_headers(),
        json={"url": pdf_url},
    )
    body = _check_response(resp, "submit URL task")
    task_id = body["data"]["task_id"]
    print(f"  ✓ Task submitted: {task_id}")
    return task_id


def poll_url_task(task_id: str) -> dict:
    """Poll a single-URL task until done. Returns result dict."""
    start = time.time()
    while time.time() - start < MAX_POLL_TIME:
        resp = requests.get(
            f"{API_BASE}/extract/task/{task_id}",
            headers=_headers(),
        )
        body = _check_response(resp, "poll task")
        state = body["data"]["state"]
        if state == "done":
            print(f"  ✓ Task complete")
            return body["data"]
        if state in ("failed", "error"):
            raise RuntimeError(f"Task failed: {body['data'].get('err_msg', state)}")
        print(f"  … status: {state}")
        time.sleep(POLL_INTERVAL)
    raise TimeoutError(f"Task {task_id} did not complete within {MAX_POLL_TIME}s")


# ── Workflow 2: Upload local files ──────────────────────────────────────────


def get_upload_urls(filenames: list[str]) -> tuple[str, list[str]]:
    """
    Request pre-signed upload URLs for a list of filenames.
    Returns (batch_id, [upload_url, ...]).
    """
    files = [{"name": name, "is_ocr": False} for name in filenames]
    resp = requests.post(
        f"{API_BASE}/file-urls/batch",
        headers=_headers(),
        json={"files": files},
    )
    body = _check_response(resp, "get upload URLs")
    data = body["data"]
    return data["batch_id"], data["file_urls"]


def upload_file(local_path: str, upload_url: str) -> None:
    """PUT a local file to the pre-signed OSS URL."""
    with open(local_path, "rb") as f:
        # The pre-signed URL is signed with an empty Content-Type,
        # so we must send exactly that to match the signature.
        resp = requests.put(
            upload_url,
            data=f,
            headers={"Content-Type": ""},
        )
    resp.raise_for_status()
    print(f"  ✓ Uploaded {os.path.basename(local_path)}")


def poll_batch(batch_id: str) -> list[dict]:
    """
    Poll a batch (file-upload) until all files are done.
    Returns list of per-file result dicts.
    """
    start = time.time()
    while time.time() - start < MAX_POLL_TIME:
        resp = requests.get(
            f"{API_BASE}/extract-results/batch/{batch_id}",
            headers=_headers(),
        )
        body = _check_response(resp, "poll batch")
        results = body["data"]["extract_result"]
        states = [r["state"] for r in results]

        if all(s == "done" for s in states):
            print(f"  ✓ Batch complete ({len(results)} files)")
            return results
        if any(s in ("failed", "error") for s in states):
            failed = [r for r in results if r["state"] in ("failed", "error")]
            raise RuntimeError(f"Some files failed: {failed}")

        print(f"  … states: {states}")
        time.sleep(POLL_INTERVAL)

    raise TimeoutError(f"Batch {batch_id} did not complete within {MAX_POLL_TIME}s")


# ── Download results ────────────────────────────────────────────────────────


def download_result(zip_url: str, output_path: str) -> str:
    """Download the result ZIP to output_path. Returns the saved path."""
    resp = requests.get(zip_url, stream=True)
    resp.raise_for_status()
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)
    print(f"  ✓ Downloaded → {output_path}")
    return output_path
