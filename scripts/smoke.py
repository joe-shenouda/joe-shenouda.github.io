#!/usr/bin/env python3
"""Smoke-test every live GitHub Pages app in a real browser."""
import os, re, sys
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

TARGETS = [
    ("portfolio", "https://joe-shenouda.github.io/", "Joe Shenouda", ".project"),
    ("IPTV-Viewer", "https://www.shenouda.nl/iptv-viewer/player/", "IPTV-Viewer", "input[aria-label='Search channels']"),
    ("cloudchef", "https://www.shenouda.nl/cloudchef/", "CloudChef", "#master-search"),
    ("osint-tools", "https://www.shenouda.nl/osint-tools/catalogue/", "OSINT", "#search"),
    ("Venice", "https://www.shenouda.nl/venice-api-image-generator2/studio/", "Venice", "#root"),
    ("dots", "https://www.shenouda.nl/dots/studio/", "Stippling", "#canvas"),
    ("TerraNova", "https://www.shenouda.nl/terranova/studio/", "Terra Nova", "canvas"),
    ("Windows-Security-Checks", "https://www.shenouda.nl/windows-security-checks/workbench/", "Windows-Security-Checks", "main"),
    ("Secure-Password-Generator", "https://www.shenouda.nl/secure-password-generator/lab/", "Secure Password", "#generate"),
    ("proxy-scraper", "https://www.shenouda.nl/proxy-scraper/dashboard/", "ProxyScraper", "#rows"),
    ("Interactive-Desktop-Environment", "https://www.shenouda.nl/interactive-desktop-environment/cyberos/", "CyberOS", "body"),
    ("infinite-minecraft-html", "https://www.shenouda.nl/infinite-minecraft-html/play/", "Infinite Minecraft", "canvas"),
    ("Threat Actor Intelligence", "https://www.shenouda.nl/threat-actor/", "Threat Actor", "#actorsGrid"),
    ("CTI Directory", "https://www.shenouda.nl/comparison/", "CTI Directory", "#cardsViewContainer"),
    ("API Discovery", "https://www.shenouda.nl/api-directory/", "API Discovery", "#catGrid"),
    ("Equal Earth", "https://www.shenouda.nl/equal-earth/", "Equal Earth", "#viewer"),
    ("Free Alternative Atlas", "https://www.shenouda.nl/atlas/", "Free Alternative Atlas", "#heroSearchForm"),
]

ANALYTICS_HOSTS = {"www.googletagmanager.com", "static.cloudflareinsights.com"}


def ignored_console_error(err):
    low = err.lower()
    if "favicon" in low or "404" in err or "failed to load resource" in low:
        return True
    # Cloudflare injects GTM/Web Analytics into shenouda.nl; strict page CSPs block them without affecting the app.
    if "content security" in low:
        match = re.search(r"loading the script '([^']+)'", low)
        if match and urlparse(match.group(1)).hostname in ANALYTICS_HOSTS:
            return True
    return False


def main():
    exe = os.environ.get("SMOKE_EXECUTABLE") or None
    args = ["--no-sandbox"]
    failed = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=exe, headless=True, args=args) if exe else pw.chromium.launch(headless=True)
        for name, url, title_part, selector in TARGETS:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)[:160]))
            page.on("console", lambda m: errors.append(m.text[:160]) if m.type == "error" else None)
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(2500)
                title = page.title()
                found = page.locator(selector).count() > 0
                ok = title_part.lower() in title.lower() and found
                # ignore favicon 404 noise
                real_errors = [e for e in errors if not ignored_console_error(e)]
                if not ok or real_errors:
                    failed.append((name, title[:60], found, real_errors[:3]))
                print(("OK  " if ok and not real_errors else "FAIL"), name, "|", title[:60], "| selector:", found, ("| errors: " + str(real_errors[:2]) if real_errors else ""), flush=True)
            except Exception as exc:
                failed.append((name, str(exc)[:160], False, []))
                print("FAIL", name, "|", str(exc)[:160], flush=True)
            finally:
                page.close()
        browser.close()
    print("Smoke result:", len(TARGETS) - len(failed), "of", len(TARGETS), "passed")
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
