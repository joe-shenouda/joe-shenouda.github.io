#!/usr/bin/env python3
"""Build health.json (and a markdown digest) for all 29 public repositories."""
from __future__ import annotations

import json
import os
import time
from typing import Any, Callable

import requests

TOKEN = os.environ.get("GITHUB_TOKEN", "")
SECURITY_TOKEN = os.environ.get("GH_SECURITY_TOKEN", "") or TOKEN
OWNER = "joe-shenouda"
REPOS = [
    "awesome-cyber-skills", "Windows-Security-Checks", "proxy-scraper", "joe-shenouda",
    "Secure-Password-Generator", "Interactive-Desktop-Environment", "infinite-minecraft-html",
    "IPTV-Viewer", "clawdbot-moltbot-openclaw-detector", "dots", "TerraNova",
    "Venice-API-Image-Generator2", "cloudchef", "joe-shenouda.github.io", "osint-tools",
    "pg-migration-skill", "agent-airlock", "agent-ctxtop", "ferrohttp", "cistep",
    "diffscope", "defenderskills", "evtxlens", "kestrelvault",
    "threat-actor-intelligence", "cti-directory", "api-discovery", "equal-earth-explorer", "free-alternative-atlas",
]
LIVE = {
    "IPTV-Viewer": "https://www.shenouda.nl/iptv-viewer/player/",
    "cloudchef": "https://www.shenouda.nl/cloudchef/",
    "osint-tools": "https://www.shenouda.nl/osint-tools/catalogue/",
    "Venice-API-Image-Generator2": "https://www.shenouda.nl/venice-api-image-generator2/studio/",
    "dots": "https://www.shenouda.nl/dots/studio/",
    "TerraNova": "https://www.shenouda.nl/terranova/studio/",
    "Windows-Security-Checks": "https://www.shenouda.nl/windows-security-checks/workbench/",
    "Interactive-Desktop-Environment": "https://www.shenouda.nl/interactive-desktop-environment/cyberos/",
    "infinite-minecraft-html": "https://www.shenouda.nl/infinite-minecraft-html/play/",
    "Secure-Password-Generator": "https://www.shenouda.nl/secure-password-generator/lab/",
    "proxy-scraper": "https://www.shenouda.nl/proxy-scraper/dashboard/",
    "joe-shenouda.github.io": "https://joe-shenouda.github.io/",
    "kestrelvault": "https://www.shenouda.nl/kestrelvault/",
    "agent-airlock": "https://www.shenouda.nl/agent-airlock/",
    "agent-ctxtop": "https://www.shenouda.nl/agent-ctxtop/",
    "diffscope": "https://www.shenouda.nl/diffscope/",
    "cistep": "https://www.shenouda.nl/cistep/",
    "ferrohttp": "https://www.shenouda.nl/ferrohttp/",
    "evtxlens": "https://www.shenouda.nl/evtxlens/",
    "defenderskills": "https://www.shenouda.nl/defenderskills/",
    "pg-migration-skill": "https://www.shenouda.nl/pg-migration-skill/",
    "clawdbot-moltbot-openclaw-detector": "https://www.shenouda.nl/clawdbot-moltbot-openclaw-detector/",
    "threat-actor-intelligence": "https://www.shenouda.nl/threat-actor/",
    "cti-directory": "https://www.shenouda.nl/comparison/",
    "api-discovery": "https://www.shenouda.nl/api-directory/",
    "equal-earth-explorer": "https://www.shenouda.nl/equal-earth/",
    "free-alternative-atlas": "https://www.shenouda.nl/atlas/",
}
NPM = {"pg-migration-skill": "pg-migration-skill-mcp"}
# Repos with an actual interactive live demo link on the /coding/ page (the remaining LIVE entries are
# project pages whose uptime is checked here but which are linked from the page as Website links).
LIVE_DEMOS = {
    "cloudchef", "Windows-Security-Checks", "osint-tools", "Interactive-Desktop-Environment",
    "IPTV-Viewer", "TerraNova", "Venice-API-Image-Generator2", "dots",
    "infinite-minecraft-html", "Secure-Password-Generator", "proxy-scraper", "joe-shenouda.github.io",
    "threat-actor-intelligence", "cti-directory", "api-discovery", "equal-earth-explorer", "free-alternative-atlas",
}


def _build_headers(token: str) -> dict[str, str]:
    base = {"Accept": "application/vnd.github+json", "User-Agent": "joe-health"}
    if token:
        base["Authorization"] = "Bearer " + token
    return base


HEADERS = _build_headers(TOKEN)
SECURITY_HEADERS = _build_headers(SECURITY_TOKEN)


def gh(path: str, *, headers: dict[str, str] = HEADERS, getter: Callable[..., Any] = requests.get) -> Any:
    try:
        r = getter("https://api.github.com" + path, headers=headers, timeout=25)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


def fetch_dependabot_alerts(
    owner: str,
    repo_name: str,
    *,
    headers: dict[str, str] = SECURITY_HEADERS,
    getter: Callable[..., Any] = requests.get,
) -> tuple[int | None, str]:
    """Fetch open Dependabot alerts, distinguishing 200 (ok), 404 (disabled), and 403 (forbidden)."""
    url = f"https://api.github.com/repos/{owner}/{repo_name}/dependabot/alerts?state=open&per_page=100"
    try:
        resp = getter(url, headers=headers, timeout=25)
    except Exception:
        return None, "error"
    if resp.status_code == 200:
        data = resp.json()
        return (len(data), "ok") if isinstance(data, list) else (None, "error")
    if resp.status_code == 404:
        return 0, "disabled"
    if resp.status_code in (401, 403):
        return None, "forbidden"
    return None, f"http_{resp.status_code}"


def resolve_live_url(name: str, repo_meta: dict[str, Any] | None = None) -> str | None:
    if name in LIVE:
        return LIVE[name]
    homepage = str((repo_meta or {}).get("homepage") or "").strip()
    if homepage.startswith(("https://", "http://")):
        return homepage
    return None


def build_markdown_digest(items: list[dict[str, Any]]) -> tuple[str, int]:
    lines = [
        "## Portfolio health digest",
        "",
        "| Repo | Release | npm | Workflow | Open alerts | Live |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    problems = 0
    for it in items:
        wf_state = it["workflow_conclusion"] or "n/a"
        if it["workflow_conclusion"] not in (None, "success"):
            problems += 1
        if it["dependabot_open"] not in (None, 0):
            problems += 1
        if it["live_status"] not in (None, 200):
            problems += 1
        live = str(it["live_status"]) if it["live_status"] is not None else "-"
        if it["dependabot_open"] is not None:
            alerts_cell = str(it["dependabot_open"])
        elif it.get("dependabot_status") == "forbidden":
            alerts_cell = "n/a (403)"
        else:
            alerts_cell = "-"
        lines.append(
            f"| {it['repo']} | {it['latest_release'] or '-'} | {it.get('npm_version') or '-'} "
            f"| {wf_state} | {alerts_cell} | {live} |"
        )
    summary = "\n".join(lines) + f"\n\nProblems: {problems}\n"
    return summary, problems


def main() -> int:
    items = []
    for name in REPOS:
        repo = gh("/repos/" + OWNER + "/" + name) or {}
        rel = gh("/repos/" + OWNER + "/" + name + "/releases/latest") or {}
        wfs = gh("/repos/" + OWNER + "/" + name + "/actions/workflows") or {}
        run_label = "no workflows"
        run_ok = None
        candidates = []
        for w in (wfs.get("workflows") or []):
            if w.get("path", "").startswith("dynamic/"):
                continue
            runs = gh("/repos/" + OWNER + "/" + name + "/actions/workflows/" + w["path"].split("/")[-1] + "/runs?per_page=5") or {}
            for wr in (runs.get("workflow_runs") or []):
                if wr.get("status") != "completed":
                    continue
                conclusion = wr.get("conclusion")
                if conclusion in (None, "skipped", "cancelled", "neutral", "action_required", "stale"):
                    continue
                candidates.append((wr.get("created_at") or "", w.get("name", "workflow"), conclusion))
                break
        if candidates:
            candidates.sort(key=lambda item: item[0], reverse=True)
            _, run_label, run_ok = candidates[0]
        alert_count, alert_status = fetch_dependabot_alerts(OWNER, name)
        live_status = None
        live_url = resolve_live_url(name, repo)
        if live_url:
            try:
                live_status = requests.get(live_url, timeout=20, headers={"User-Agent": "Mozilla/5.0"}).status_code
            except Exception:
                live_status = 0
        npm_version = None
        if name in NPM:
            try:
                npm_resp = requests.get("https://registry.npmjs.org/" + NPM[name] + "/latest", timeout=20)
                if npm_resp.status_code == 200:
                    npm_version = npm_resp.json().get("version")
            except Exception:
                npm_version = None
        item = {
            "repo": name,
            "description": repo.get("description") or "",
            "homepage": repo.get("homepage") or "",
            "stars": repo.get("stargazers_count", 0),
            "latest_release": rel.get("tag_name") or None,
            "workflow": run_label,
            "workflow_conclusion": run_ok,
            "dependabot_open": alert_count,
            "dependabot_status": alert_status,
            "live_url": live_url,
            "live_status": live_status,
            "live_demo": name in LIVE_DEMOS,
        }
        if npm_version:
            item["npm_version"] = npm_version
        items.append(item)

    out_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "health.json")
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "repos": items}, fh, indent=1)

    summary, problems = build_markdown_digest(items)
    with open(os.path.join(os.path.dirname(out_path), "health.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(summary)
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as fh:
            fh.write(summary)
    print("health.json written for", len(items), "repos; problems:", problems)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
