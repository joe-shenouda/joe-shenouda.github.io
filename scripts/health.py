#!/usr/bin/env python3
"""Build health.json (and a markdown digest) for all 24 public repositories."""
import json, os, sys, time
import requests

TOKEN = os.environ.get("GITHUB_TOKEN", "")
OWNER = "joe-shenouda"
REPOS = ["awesome-cyber-skills","Windows-Security-Checks","proxy-scraper","joe-shenouda","Secure-Password-Generator","Interactive-Desktop-Environment","infinite-minecraft-html","IPTV-Viewer","clawdbot-moltbot-openclaw-detector","dots","TerraNova","Venice-API-Image-Generator2","cloudchef","joe-shenouda.github.io","osint-tools","pg-migration-skill","agent-airlock","agent-ctxtop","ferrohttp","cistep","diffscope","defenderskills","evtxlens","kestrelvault"]
LIVE = {
  "IPTV-Viewer": "https://joe-shenouda.github.io/IPTV-Viewer/",
  "cloudchef": "https://joe-shenouda.github.io/cloudchef/",
  "osint-tools": "https://joe-shenouda.github.io/osint-tools/",
  "Venice-API-Image-Generator2": "https://joe-shenouda.github.io/Venice-API-Image-Generator2/",
  "dots": "https://joe-shenouda.github.io/dots/",
  "TerraNova": "https://joe-shenouda.github.io/TerraNova/",
  "Windows-Security-Checks": "https://joe-shenouda.github.io/Windows-Security-Checks/",
  "Interactive-Desktop-Environment": "https://joe-shenouda.github.io/Interactive-Desktop-Environment/",
  "infinite-minecraft-html": "https://joe-shenouda.github.io/infinite-minecraft-html/",
  "Secure-Password-Generator": "https://joe-shenouda.github.io/Secure-Password-Generator/",
  "proxy-scraper": "https://joe-shenouda.github.io/proxy-scraper/",
  "joe-shenouda.github.io": "https://joe-shenouda.github.io/",
}
NPM = {"pg-migration-skill": "pg-migration-skill-mcp"}
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "joe-health", "Authorization": "Bearer " + TOKEN} if TOKEN else {"Accept": "application/vnd.github+json", "User-Agent": "joe-health"}

def gh(path):
    try:
        r = requests.get("https://api.github.com" + path, headers=HEADERS, timeout=25)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None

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
    alerts = gh("/repos/" + OWNER + "/" + name + "/dependabot/alerts?state=open&per_page=100")
    alert_count = len(alerts) if isinstance(alerts, list) else None
    live_status = None
    if name in LIVE:
        try:
            live_status = requests.get(LIVE[name], timeout=20, headers={"User-Agent": "Mozilla/5.0"}).status_code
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
        "live_status": live_status,
    }
    if npm_version:
        item["npm_version"] = npm_version
    items.append(item)

out_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "health.json")
with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
    json.dump({"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "repos": items}, fh, indent=1)

lines = ["## Portfolio health digest", "", "| Repo | Release | npm | Workflow | Open alerts | Live |", "| --- | --- | --- | --- | --- | --- |"]
problems = 0
for it in items:
    wf_state = it["workflow_conclusion"] or "n/a"
    if it["workflow_conclusion"] not in (None, "success"): problems += 1
    if it["dependabot_open"] not in (None, 0): problems += 1
    if it["live_status"] not in (None, 200): problems += 1
    live = str(it["live_status"]) if it["live_status"] is not None else "-"
    lines.append("| " + it["repo"] + " | " + str(it["latest_release"] or "-") + " | " + str(it.get("npm_version") or "-") + " | " + wf_state + " | " + str(it["dependabot_open"] if it["dependabot_open"] is not None else "-") + " | " + live + " |")
summary = "\n".join(lines) + "\n\nProblems: " + str(problems) + "\n"
open(os.path.join(os.path.dirname(out_path), "health.md"), "w", encoding="utf-8", newline="\n").write(summary)
step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
if step_summary:
    with open(step_summary, "a", encoding="utf-8") as fh:
        fh.write(summary)
print("health.json written for", len(items), "repos; problems:", problems)
