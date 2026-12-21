#!/usr/bin/env python3
"""Sync check: https://www.shenouda.nl/coding/ against live GitHub, PyPI, npm and health data.

The /coding/ page is a static snapshot generated from the GitHub API, PyPI and npm
(repository cards, star/fork counts, group counts, stats bar and package badges).
This script reports drift between that snapshot and the live repositories.

Hard drift (exit 1):
  - public repository set changed (new repo missing from the page, or the page lists a repo that is no longer public)
  - any count claim on the page (meta/OG descriptions, hero, stats bar, filter chips, group headers, showing counter) is wrong
  - a stats-bar claim is no longer true (stars/forks floor violated, live demo count, PyPI count, npm count)
  - expected PyPI/npm package badge or link missing, or an unexpected package claim
  - a live demo repo from health.json has no live link on its page card
  - a repository card lacks its Website link to the shenouda.nl project page (SITE_PAGES), or that link is dead
  - a PyPI/npm/live link on the page is dead

Soft drift (reported; exit 1 only with --strict):
  - per-repo star/fork counts, language, license or fork flag changed since the snapshot
  - total stars/forks or the quick-path star count changed
  - snapshot/updated date older than --max-age-days (default 7)

Usage: python coding_page_sync_check.py [--page PATH] [--strict] [--max-age-days N] [--skip-links] [--json PATH]
"""
import argparse
import datetime
import html as htmllib
import json
import os
import re
import shutil
import subprocess
import sys
import time

PAGE_URL = "https://www.shenouda.nl/coding/"
HEALTH_URL = "https://joe-shenouda.github.io/health.json"
API = "https://api.github.com"
OWNER = "joe-shenouda"

# Published packages expected on the page. Keep in sync with pypi_sweep_check.py (PKGS) and ops/README.md.
PYPI_PACKAGES = {
    "agent-airlock": "agent-airlock-cli",
    "agent-ctxtop": "agent-ctxtop",
    "cistep": "cistep",
    "diffscope": "diffscope-cli",
    "defenderskills": "defenderskills",
}
NPM_PACKAGES = {"pg-migration-skill": "pg-migration-skill-mcp"}
# The page lists the maintained repositories. Upstream contribution forks (for example the
# awesome-* lists forked to open PRs) are not maintained projects and stay off the page;
# osint-tools is fork-flagged on GitHub but is a maintained flagship, so it is included.
MAINTAINED_FORKS = {"osint-tools"}
# Project pages on shenouda.nl that every /coding/ repository card should link to (the "Website" link).
SITE_PAGES = {
    "agent-airlock": "https://www.shenouda.nl/agent-airlock/",
    "agent-ctxtop": "https://www.shenouda.nl/agent-ctxtop/",
    "cistep": "https://www.shenouda.nl/cistep/",
    "defenderskills": "https://www.shenouda.nl/defenderskills/",
    "diffscope": "https://www.shenouda.nl/diffscope/",
    "evtxlens": "https://www.shenouda.nl/evtxlens/",
    "ferrohttp": "https://www.shenouda.nl/ferrohttp/",
    "kestrelvault": "https://www.shenouda.nl/kestrelvault/",
    "pg-migration-skill": "https://www.shenouda.nl/pg-migration-skill/",
    "cloudchef": "https://www.shenouda.nl/cloudchef/",
    "clawdbot-moltbot-openclaw-detector": "https://www.shenouda.nl/clawdbot-moltbot-openclaw-detector/",
    "Windows-Security-Checks": "https://www.shenouda.nl/windows-security-checks/",
    "awesome-cyber-skills": "https://www.shenouda.nl/awesome-cyber-skills/",
    "osint-tools": "https://www.shenouda.nl/osint-tools/",
    "Interactive-Desktop-Environment": "https://www.shenouda.nl/interactive-desktop-environment/",
    "IPTV-Viewer": "https://www.shenouda.nl/iptv-viewer/",
    "TerraNova": "https://www.shenouda.nl/terranova/",
    "Venice-API-Image-Generator2": "https://www.shenouda.nl/venice-api-image-generator2/",
    "dots": "https://www.shenouda.nl/dots/",
    "infinite-minecraft-html": "https://www.shenouda.nl/infinite-minecraft-html/",
    "Secure-Password-Generator": "https://www.shenouda.nl/secure-password-generator/",
    "proxy-scraper": "https://www.shenouda.nl/proxy-scraper/",
}


def norm(text):
    text = re.sub(r"<[^>]+>", "", text or "")
    text = htmllib.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def parse_int(text):
    return int(str(text).replace(",", "").strip())


def curl_bin():
    return shutil.which("curl.exe") or shutil.which("curl") or "curl"


def get_token():
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        return tok.strip()
    try:
        p = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
                           capture_output=True, text=True, timeout=20)
        for line in p.stdout.splitlines():
            if line.startswith("password="):
                return line.split("=", 1)[1].strip()
    except Exception:
        pass
    return None


BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def http_get(url, token=None, timeout=45, accept="application/vnd.github+json", browser=False):
    cmd = [curl_bin(), "-sS", "-L", "--compressed", "--max-time", str(timeout), "-w", "\n%{http_code}", "-K", "-"]
    if sys.platform == "win32":
        cmd.insert(1, "--ssl-no-revoke")
    if browser:
        # shenouda.nl sits behind Cloudflare, which answers plain curl clients from datacenter IPs with 429
        cfg = ('header = "User-Agent: %s"\n' % BROWSER_UA +
               'header = "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"\n' +
               'header = "Accept-Language: en-US,en;q=0.9"\n')
    else:
        cfg = 'header = "User-Agent: joe-coding-sync"\nheader = "Accept: %s"\n' % accept
    if token and url.startswith(API):
        cfg += 'header = "Authorization: Bearer %s"\n' % token
    try:
        p = subprocess.run(cmd + [url], input=cfg, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout + 25)
    except Exception as exc:
        return 0, "request failed: %s" % exc
    out = p.stdout or ""
    body, sep, code = out.rpartition("\n")
    status = int(code) if sep and code.strip().isdigit() else 0
    return status, body


def api_json(path, token):
    status, body = http_get(API + path, token)
    if status != 200:
        return None, "GitHub API %s -> HTTP %s" % (path, status)
    try:
        return json.loads(body), None
    except ValueError as exc:
        return None, "GitHub API %s returned invalid JSON: %s" % (path, exc)


def parse_page(doc):
    body = doc[doc.find("<body"):] if "<body" in doc else doc
    page = {}

    stats = {}
    for m in re.finditer(r'<div class="stat"><strong>([^<]+)</strong><span>([^<]+)</span></div>', body):
        stats[htmllib.unescape(m.group(2)).strip()] = htmllib.unescape(m.group(1)).strip()
    page["stats"] = stats

    filters = {}
    for m in re.finditer(r'<button class="repo-chip"[^>]*?data-filter="([^"]+)"[^>]*?>(.*?)<span class="n">(\d+)</span></button>', body, re.S):
        filters[m.group(1)] = {"label": norm(m.group(2)), "count": int(m.group(3))}
    page["filters"] = filters

    cards = {}
    for m in re.finditer(r'<article class="repo-card"([^>]*)>(.*?)</article>', body, re.S):
        attrs, blk = m.group(1), m.group(2)
        catm = re.search(r'data-cat="([^"]+)"', attrs)
        hm = re.search(r'<h4><a[^>]*href="https://github\.com/joe-shenouda/([^"]+)"[^>]*>([^<]+)</a></h4>', blk)
        if not hm:
            continue
        card = {
            "title": htmllib.unescape(hm.group(2)).strip(),
            "cat": catm.group(1) if catm else "",
            "stars": None, "forks": None, "language": None, "license": None,
            "pkgs": [], "pypi": [], "npm": [], "live": [], "site": [], "github": False,
            "demo_label": None, "is_fork_chip": False, "desc": None,
        }
        sm = re.search(r'<span class="stars" title="[\d,]+ GitHub stars">.*?</svg>([\d,]+)</span>', blk, re.S)
        if sm:
            card["stars"] = parse_int(sm.group(1))
        dm = re.search(r'<p class="repo-desc">(.*?)</p>', blk, re.S)
        if dm:
            card["desc"] = norm(dm.group(1))
        mm = re.search(r'<div class="repo-meta">(.*?)</div>', blk, re.S)
        meta = mm.group(1) if mm else ""
        lm = re.search(r'<span class="chip"><span class="dot"[^>]*></span>([^<]+)</span>', meta)
        if lm:
            card["language"] = lm.group(1).strip()
        card["pkgs"] = [x.strip() for x in re.findall(r'<span class="chip pkg">([^<]+)</span>', meta)]
        dm2 = re.search(r'<span class="chip demo">([^<]+)</span>', meta)
        if dm2:
            card["demo_label"] = dm2.group(1).strip()
        card["is_fork_chip"] = 'class="chip fork"' in meta
        for chip in re.findall(r'<span class="chip">([^<]+)</span>', meta):
            chip = chip.strip()
            if not chip:
                continue
            if re.match(r"^[\d,]+ forks?$", chip):
                card["forks"] = parse_int(chip.split()[0])
            else:
                card["license"] = chip
        lmm = re.search(r'<div class="repo-links">(.*?)</div>', blk, re.S)
        if lmm:
            for href, label in re.findall(r'<a class="rlink[^"]*"[^>]*href="([^"]+)"[^>]*>([^<]+)', lmm.group(1)):
                if "github.com/joe-shenouda/" in href:
                    card["github"] = True
                elif "pypi.org/project/" in href:
                    pm = re.search(r"/project/([^/]+)/?", href)
                    if pm:
                        card["pypi"].append(pm.group(1))
                elif "npmjs.com/package/" in href:
                    card["npm"].append(href.rstrip("/").split("/package/")[-1])
                elif href.startswith("https://www.shenouda.nl/") and "/coding" not in href:
                    card["site"].append(href)
                else:
                    card["live"].append(href)
        cards[hm.group(1)] = card
    page["cards"] = cards

    groups = {}
    for ch in body.split('<div class="repo-group"')[1:]:
        gm = re.match(r'\s*data-group="([^"]+)"', ch)
        if not gm:
            continue
        cnt = len(re.findall(r'<article class="repo-card"', ch))
        hm = re.search(r'<span class="cnt">\s*(\d+)\s+repositories?\s*</span>', ch)
        groups[gm.group(1)] = {"cards": cnt, "claimed": int(hm.group(1)) if hm else None}
    page["groups"] = groups

    claims = []
    for m in re.finditer(r'Explore\s+(\d+)\s+open-source repositories', doc):
        claims.append(("meta description", int(m.group(1))))
    for m in re.finditer(r'(\d+)\s+open-source repositories:', doc):
        claims.append(("og/twitter description", int(m.group(1))))
    for m in re.finditer(r'Open source\s*(?:&middot;|\u00b7)\s*(\d+)\s+repositories', doc):
        claims.append(("hero eyebrow", int(m.group(1))))
    for m in re.finditer(r'All\s+(\d+)\s+repositories are public on GitHub', doc):
        claims.append(("hero copy", int(m.group(1))))
    for m in re.finditer(r'All\s+(\d+)\s+repositories on GitHub', doc):
        claims.append(("quick path", int(m.group(1))))
    for m in re.finditer(r'(\d+)\s+repositories in five groups', doc):
        claims.append(("section lead", int(m.group(1))))
    for m in re.finditer(r'Showing\s+(\d+)\s+of\s+(\d+)\s+repositories', doc):
        claims.append(("showing counter (shown)", int(m.group(1))))
        claims.append(("showing counter (total)", int(m.group(2))))
    page["claims"] = claims

    # quick paths: GitHub repo links or live-demo links that map back to a card
    live_index = {}
    for repo, card in cards.items():
        for u in card["live"]:
            live_index[u.rstrip("/")] = repo
    quick_map, quick_unmapped = [], []
    for href, title in re.findall(r'<a class="quick-path"[^>]*href="([^"]+)"[^>]*>\s*<span><strong>([^<]+)</strong>', body, re.S):
        m = re.match(r'https://github\.com/joe-shenouda/([^/?#]+)$', href)
        if m:
            quick_map.append(m.group(1))
            continue
        key = href.rstrip("/")
        if key in live_index:
            quick_map.append(live_index[key])
            continue
        if "github.com/joe-shenouda" in href and "tab=repositories" in href:
            continue
        quick_unmapped.append(href)
    page["quick_paths"] = quick_map
    page["quick_unmapped"] = quick_unmapped
    qm = re.search(r'<strong>Awesome Cyber Skills</strong><span>([^<]+)</span>', body)
    page["quick_top_stars"] = parse_int(re.search(r'([\d,]+)\s+stars', qm.group(1)).group(1)) if qm and re.search(r'([\d,]+)\s+stars', qm.group(1)) else None

    def parse_date(m):
        if not m:
            return None
        try:
            return datetime.datetime.strptime(m.group(1), "%d %B %Y").date()
        except ValueError:
            return None
    page["snapshot_date"] = parse_date(re.search(r'read from GitHub, PyPI and npm on (\d{1,2} [A-Za-z]+ \d{4})', doc))
    page["updated_date"] = parse_date(re.search(r'Page last updated:\s*(\d{1,2} [A-Za-z]+ \d{4})', doc))
    return page


def check(page, live, health_live, today, max_age_days, skip_links):
    hard, soft = [], []
    cards = page["cards"]
    page_set, live_set = set(cards), set(live)
    expected = len(live_set)

    missing_page = sorted(live_set - page_set)
    missing_live = sorted(page_set - live_set)
    if missing_page:
        hard.append("new public repo(s) missing from the page: " + ", ".join(missing_page))
    if missing_live:
        hard.append("page lists repo(s) that are no longer public on GitHub: " + ", ".join(missing_live))

    for label, val in page["claims"]:
        if val != expected:
            hard.append("count claim [%s] says %d, GitHub has %d public repos" % (label, val, expected))

    stats = page["stats"]
    if "public repositories" in stats:
        try:
            if parse_int(stats["public repositories"]) != expected:
                hard.append("stats bar public repositories says %s, GitHub has %d" % (stats["public repositories"], expected))
        except ValueError:
            hard.append("stats bar public repositories value unreadable: %r" % stats["public repositories"])
    else:
        hard.append("stats bar: no 'public repositories' entry found")

    filters, groups = page["filters"], page["groups"]
    if "all" in filters and filters["all"]["count"] != expected:
        hard.append("filter chip 'All' says %d, GitHub has %d public repos" % (filters["all"]["count"], expected))
    for key, g in sorted(groups.items()):
        if g["claimed"] != g["cards"]:
            hard.append("group %s header says %s repositories but has %d cards" % (key, g["claimed"], g["cards"]))
        f = filters.get(key)
        if f is None:
            hard.append("filter chip missing for group %s" % key)
        elif f["count"] != g["cards"]:
            hard.append("filter chip %s (%s) says %d, group has %d cards" % (key, f["label"], f["count"], g["cards"]))
    group_cards = sum(g["cards"] for g in groups.values())
    if group_cards != expected:
        hard.append("groups hold %d cards, GitHub has %d public repos" % (group_cards, expected))

    live_stars = sum(r["stargazers_count"] for r in live.values())
    live_forks = sum(r["forks_count"] for r in live.values())

    def floor_of(key):
        val = stats.get(key)
        if not val:
            return None
        m = re.search(r"([\d,]+)\+", val)
        return parse_int(m.group(1)) if m else None

    stars_floor = floor_of("GitHub stars")
    if stars_floor is None:
        hard.append("stats bar: no 'GitHub stars' floor found")
    elif live_stars < stars_floor:
        hard.append("stats bar claims %s GitHub stars but live total is %d" % (stats.get("GitHub stars"), live_stars))
    forks_floor = floor_of("forks")
    if forks_floor is None:
        hard.append("stats bar: no 'forks' floor found")
    elif live_forks < forks_floor:
        hard.append("stats bar claims %s forks but live total is %d" % (stats.get("forks"), live_forks))

    page_stars_total = sum(c["stars"] or 0 for c in cards.values())
    page_forks_total = sum(c["forks"] or 0 for c in cards.values())
    if page_stars_total != live_stars:
        soft.append("total stars: page %d, live %d" % (page_stars_total, live_stars))
    if page_forks_total != live_forks:
        soft.append("total forks: page %d, live %d" % (page_forks_total, live_forks))

    # live web demos
    live_repos = sorted(r for r, c in cards.items() if c["live"])
    try:
        demo_claim = parse_int(stats.get("live web demos", ""))
    except ValueError:
        demo_claim = None
        hard.append("stats bar: no readable 'live web demos' entry")
    if demo_claim is not None and demo_claim != len(live_repos):
        hard.append("stats bar says %d live web demos, page cards carry live links for %d repos" % (demo_claim, len(live_repos)))
    if health_live is not None:
        no_link = sorted(health_live - set(live_repos))
        if no_link:
            hard.append("health.json lists live site(s) with no live link on the page: " + ", ".join(no_link))
        extra = sorted(set(live_repos) - health_live)
        if extra:
            soft.append("page lists live link(s) for repo(s) not in health.json LIVE: " + ", ".join(extra))

    # published packages
    page_pypi = sorted(r for r, c in cards.items() if c["pypi"])
    try:
        pypi_claim = parse_int(stats.get("PyPI packages", ""))
    except ValueError:
        pypi_claim = None
        hard.append("stats bar: no readable 'PyPI packages' entry")
    if pypi_claim is not None and pypi_claim != len(page_pypi):
        hard.append("stats bar says %d PyPI packages, page cards link %d" % (pypi_claim, len(page_pypi)))
    for repo, dist in sorted(PYPI_PACKAGES.items()):
        card = cards.get(repo)
        if card is None:
            hard.append("PyPI package repo %s is not on the page" % repo)
        elif dist not in card["pypi"]:
            hard.append("page card for %s lacks the PyPI link to %s" % (repo, dist))
    for repo in page_pypi:
        if repo not in PYPI_PACKAGES:
            hard.append("page claims a PyPI package for %s, which is not in the published package list" % repo)

    page_npm = sorted(r for r, c in cards.items() if c["npm"])
    try:
        npm_claim = parse_int(stats.get("npm package", ""))
    except ValueError:
        npm_claim = None
        hard.append("stats bar: no readable 'npm package' entry")
    if npm_claim is not None and npm_claim != len(page_npm):
        hard.append("stats bar says %d npm package(s), page cards link %d" % (npm_claim, len(page_npm)))
    for repo, pkg in sorted(NPM_PACKAGES.items()):
        card = cards.get(repo)
        if card is None:
            hard.append("npm package repo %s is not on the page" % repo)
        elif pkg not in card["npm"]:
            hard.append("page card for %s lacks the npm link to %s" % (repo, pkg))
    for repo in page_npm:
        if repo not in NPM_PACKAGES:
            hard.append("page claims an npm package for %s, which is not in the npm package list" % repo)

    # repo websites on shenouda.nl: every maintained project card links to its own page
    for repo, url in sorted(SITE_PAGES.items()):
        card = cards.get(repo)
        if card is None:
            hard.append("repo %s with a project page is not on the page" % repo)
        elif url not in card["site"]:
            hard.append("page card for %s lacks the Website link to %s" % (repo, url))

    # quick paths: the top-starred repos should be featured
    quick = page["quick_paths"]
    for repo in quick:
        if repo not in live_set:
            hard.append("quick path links a repository that is not public: " + repo)
    for href in page.get("quick_unmapped", []):
        soft.append("quick path links a target that matches no repository or live demo: " + href)
    top = sorted(live.values(), key=lambda r: (-r["stargazers_count"], r["name"]))
    if top and top[0]["name"] not in quick:
        hard.append("quick paths do not feature the most-starred repo (%s)" % top[0]["name"])
    if len(top) > 1 and top[1]["name"] not in quick:
        soft.append("quick paths do not feature the second most-starred repo (%s)" % top[1]["name"])
    if page["quick_top_stars"] is not None and "awesome-cyber-skills" in live:
        if page["quick_top_stars"] != live["awesome-cyber-skills"]["stargazers_count"]:
            soft.append("quick path stars text: page %d, live %d" % (page["quick_top_stars"], live["awesome-cyber-skills"]["stargazers_count"]))

    # per-card soft comparisons
    for repo in sorted(page_set & live_set):
        card, r = cards[repo], live[repo]
        if card["stars"] is not None and card["stars"] != r["stargazers_count"]:
            soft.append("%s stars: page %d, live %d" % (repo, card["stars"], r["stargazers_count"]))
        live_forks_repo = r["forks_count"]
        page_forks_repo = card["forks"] or 0
        if page_forks_repo != live_forks_repo:
            soft.append("%s forks: page %d, live %d" % (repo, page_forks_repo, live_forks_repo))
        if (card["language"] or None) != (r.get("language") or None):
            soft.append("%s language: page %s, live %s" % (repo, card["language"], r.get("language")))
        live_lic = (r.get("license") or {}).get("spdx_id") or None
        if (card["license"] or None) != live_lic:
            soft.append("%s license: page %s, live %s" % (repo, card["license"], live_lic))
        if bool(r.get("fork")) != card["is_fork_chip"]:
            soft.append("%s fork flag: page chip=%s, live fork=%s" % (repo, card["is_fork_chip"], bool(r.get("fork"))))
        if not card["github"]:
            soft.append("%s card has no GitHub link" % repo)

    # snapshot freshness
    snap, upd = page["snapshot_date"], page["updated_date"]
    if snap is None:
        soft.append("snapshot date ('read from GitHub, PyPI and npm on ...') not found on the page")
    else:
        age = (today - snap).days
        if age > max_age_days:
            soft.append("snapshot is %d days old (max %d): regenerate the page or confirm the numbers" % (age, max_age_days))
    if upd is None:
        soft.append("'Page last updated' date not found on the page")

    # link status checks
    if not skip_links:
        checked = set()
        for repo in sorted(page_set):
            card = cards[repo]
            for dist in card["pypi"]:
                url = "https://pypi.org/pypi/%s/json" % dist
                if url in checked:
                    continue
                checked.add(url)
                # use a shorter timeout: this is a small JSON endpoint
                status, _ = http_get(url, timeout=40, accept="application/json")
                if status != 200:
                    hard.append("PyPI link for %s is dead (%s -> HTTP %s)" % (repo, dist, status))
            for pkg in card["npm"]:
                url = "https://registry.npmjs.org/%s/latest" % pkg
                if url in checked:
                    continue
                checked.add(url)
                status, _ = http_get(url, timeout=40, accept="application/json")
                if status != 200:
                    hard.append("npm link for %s is dead (%s -> HTTP %s)" % (repo, pkg, status))
            for url in card["live"]:
                if url in checked:
                    continue
                checked.add(url)
                status, _ = http_get(url, timeout=45, accept="text/html")
                if status != 200:
                    hard.append("live link for %s is not 200: %s -> HTTP %s" % (repo, url, status))
            for url in card["site"]:
                if url in checked:
                    continue
                checked.add(url)
                status, _ = http_get(url, timeout=45, accept="text/html")
                if status != 200:
                    hard.append("website link for %s is not 200: %s -> HTTP %s" % (repo, url, status))

    return hard, soft


def main():
    ap = argparse.ArgumentParser(description="Check shenouda.nl/coding/ against live repository data.")
    ap.add_argument("--page", help="read the page HTML from a local file instead of fetching " + PAGE_URL)
    ap.add_argument("--strict", action="store_true", help="treat soft drift as failure")
    ap.add_argument("--max-age-days", type=int, default=7, help="soft drift once the snapshot is older than this (default 7)")
    ap.add_argument("--skip-links", action="store_true", help="skip HTTP checks on PyPI/npm/live links")
    ap.add_argument("--json", dest="json_path", help="also write the result as JSON to this path")
    args = ap.parse_args()

    if args.page:
        try:
            doc = open(args.page, encoding="utf-8", errors="replace").read()
        except OSError as exc:
            print("ERROR: cannot read %s: %s" % (args.page, exc))
            return 2
        source = args.page
    else:
        status, doc = 0, ""
        for attempt in range(3):
            status, doc = http_get(PAGE_URL, timeout=60, browser=True)
            if status == 200 and "<html" in doc.lower():
                break
            if status in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(6 + 9 * attempt)
                continue
            break
        if status != 200 or "<html" not in doc.lower():
            print("ERROR: could not fetch %s (HTTP %s)" % (PAGE_URL, status))
            return 2
        source = PAGE_URL

    token = get_token()
    repos, err = api_json("/users/%s/repos?per_page=100&type=owner" % OWNER, token)
    if err:
        print("ERROR: " + err)
        return 2
    excluded = sorted(r["name"] for r in repos if r.get("fork") and r["name"] not in MAINTAINED_FORKS)
    live = {r["name"]: r for r in repos if (not r.get("fork")) or r["name"] in MAINTAINED_FORKS}

    health_live = None
    status, hbody = http_get(HEALTH_URL, timeout=45, accept="application/json")
    if status == 200:
        try:
            health_live = {r["repo"] for r in json.loads(hbody)["repos"] if r.get("live_status") is not None}
        except Exception:
            health_live = None

    page = parse_page(doc)
    today = datetime.datetime.now(datetime.timezone.utc).date()
    hard, soft = check(page, live, health_live, today, args.max_age_days, args.skip_links)

    snap = page["snapshot_date"].isoformat() if page["snapshot_date"] else "unknown"
    upd = page["updated_date"].isoformat() if page["updated_date"] else "unknown"
    print("=== shenouda.nl/coding sync check ===")
    print("source: %s" % source)
    print("page: last updated %s, snapshot %s; live: %d public repos, %d stars, %d forks; health live demos: %s" % (
        upd, snap, len(live), sum(r["stargazers_count"] for r in live.values()), sum(r["forks_count"] for r in live.values()),
        len(health_live) if health_live is not None else "unavailable"))
    if excluded:
        print("maintained scope: %d repos (excluded contribution forks: %s)" % (len(live), ", ".join(excluded)))
    print("repos on page: %d; live links: %d; website links: %d; PyPI links: %d; npm links: %d" % (
        len(page["cards"]), sum(1 for c in page["cards"].values() if c["live"]),
        sum(1 for c in page["cards"].values() if c["site"]),
        sum(1 for c in page["cards"].values() if c["pypi"]), sum(1 for c in page["cards"].values() if c["npm"])))
    if hard:
        print("HARD DRIFT (%d) - page out of sync, regenerate it:" % len(hard))
        for item in hard:
            print("  [FAIL] " + item)
    if soft:
        print("SOFT DRIFT (%d) - refresh recommended:" % len(soft))
        for item in soft:
            print("  [warn] " + item)
    if hard:
        print("RESULT: OUT OF SYNC - %d hard problem(s), %d soft warning(s)." % (len(hard), len(soft)))
    elif soft and args.strict:
        print("RESULT: OUT OF SYNC (strict mode) - %d soft warning(s) treated as failure." % len(soft))
    elif soft:
        print("RESULT: IN SYNC (soft drift only; refresh recommended).")
    else:
        print("RESULT: IN SYNC - page matches live repositories.")
    if args.json_path:
        with open(args.json_path, "w", encoding="utf-8") as fh:
            json.dump({"source": source, "hard": hard, "soft": soft,
                       "page_repos": sorted(page["cards"]), "live_repos": sorted(live),
                       "snapshot_date": snap, "updated_date": upd}, fh, indent=1)
    if hard or (args.strict and soft):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
