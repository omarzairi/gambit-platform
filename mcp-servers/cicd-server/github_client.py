"""Thin wrapper over the GitHub REST API for CI/CD operations.

Only this module talks HTTP. Auth via GITHUB_TOKEN; never shells out.
"""
from __future__ import annotations

import config
import httpx

GITHUB_API = "https://api.github.com"
_TIMEOUT = 30.0


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {config.GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _repo_url(path: str) -> str:
    return f"{GITHUB_API}/repos/{config.GITHUB_REPO}{path}"


def trigger_pipeline(workflow: str, ref: str = "main") -> dict:
    try:
        resp = httpx.post(
            _repo_url(f"/actions/workflows/{workflow}/dispatches"),
            headers=_headers(),
            json={"ref": ref},
            timeout=_TIMEOUT,
        )
    except httpx.HTTPError as exc:
        return {"ok": False, "status_code": 0, "message": f"request failed: {exc}"}
    ok = resp.status_code == 204
    message = "workflow dispatched" if ok else f"dispatch failed: {resp.text[:300]}"
    return {"ok": ok, "status_code": resp.status_code, "message": message}


def get_pipeline_status(run_id: int | None = None) -> dict:
    try:
        if run_id is not None:
            resp = httpx.get(_repo_url(f"/actions/runs/{run_id}"), headers=_headers(), timeout=_TIMEOUT)
            resp.raise_for_status()
            raw_runs = [resp.json()]
        else:
            resp = httpx.get(_repo_url("/actions/runs?per_page=1"), headers=_headers(), timeout=_TIMEOUT)
            resp.raise_for_status()
            raw_runs = resp.json().get("workflow_runs", [])
    except httpx.HTTPError as exc:
        return {"ok": False, "status_code": 0, "runs": [], "message": f"request failed: {exc}"}

    runs = [
        {
            "id": r.get("id"),
            "name": r.get("name"),
            "status": r.get("status"),
            "conclusion": r.get("conclusion"),
            "html_url": r.get("html_url"),
            "head_branch": r.get("head_branch"),
        }
        for r in raw_runs
    ]
    return {"ok": True, "status_code": resp.status_code, "runs": runs}


def get_scan_report(run_id: int | None = None) -> dict:
    try:
        if run_id is None:
            latest = httpx.get(_repo_url("/actions/runs?per_page=1"), headers=_headers(), timeout=_TIMEOUT)
            latest.raise_for_status()
            runs = latest.json().get("workflow_runs", [])
            if not runs:
                return {"ok": True, "status_code": latest.status_code, "run_id": None, "jobs": [], "artifacts": []}
            run_id = runs[0].get("id")

        jobs_resp = httpx.get(_repo_url(f"/actions/runs/{run_id}/jobs"), headers=_headers(), timeout=_TIMEOUT)
        jobs_resp.raise_for_status()
        arts_resp = httpx.get(_repo_url(f"/actions/runs/{run_id}/artifacts"), headers=_headers(), timeout=_TIMEOUT)
        arts_resp.raise_for_status()
    except httpx.HTTPError as exc:
        return {"ok": False, "status_code": 0, "run_id": run_id, "jobs": [], "artifacts": [], "message": f"request failed: {exc}"}

    jobs = [
        {"name": j.get("name"), "status": j.get("status"), "conclusion": j.get("conclusion")}
        for j in jobs_resp.json().get("jobs", [])
    ]
    artifacts = [
        {"name": a.get("name"), "url": a.get("archive_download_url")}
        for a in arts_resp.json().get("artifacts", [])
    ]
    return {"ok": True, "status_code": jobs_resp.status_code, "run_id": run_id, "jobs": jobs, "artifacts": artifacts}
