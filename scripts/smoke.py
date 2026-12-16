#!/usr/bin/env python3
"""Smoke-test every live GitHub Pages app in a real browser."""
import os, sys
from playwright.sync_api import sync_playwright

TARGETS = [
    ("portfolio", "https://joe-shenouda.github.io/", "Joe Shenouda", ".project"),
    ("IPTV-Viewer", "https://joe-shenouda.github.io/IPTV-Viewer/", "IPTV-Viewer", "input[aria-label='Search channels']"),
    ("cloudchef", "https://joe-shenouda.github.io/cloudchef/", "CloudChef", "#master-search"),
    ("osint-tools", "https://joe-shenouda.github.io/osint-tools/", "OSINT", "#search"),
    ("Venice", "https://joe-shenouda.github.io/Venice-API-Image-Generator2/", "Venice", "#root"),
    ("dots", "https://joe-shenouda.github.io/dots/", "Stippling", "#canvas"),
    ("TerraNova", "https://joe-shenouda.github.io/TerraNova/", "Terra Nova", "canvas"),
    ("Windows-Security-Checks", "https://joe-shenouda.github.io/Windows-Security-Checks/", "Windows-Security-Checks", "main"),
    ("Secure-Password-Generator", "https://joe-shenouda.github.io/Secure-Password-Generator/", "Secure Password", "#generate"),
    ("proxy-scraper", "https://joe-shenouda.github.io/proxy-scraper/", "ProxyScraper", "#rows"),
    ("Interactive-Desktop-Environment", "https://joe-shenouda.github.io/Interactive-Desktop-Environment/", "Cyber-Consult Desktop", "body"),
    ("infinite-minecraft-html", "https://joe-shenouda.github.io/infinite-minecraft-html/", "Infinite Minecraft", "canvas"),
]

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
                real_errors = [e for e in errors if "favicon" not in e.lower() and "404" not in e and "Failed to load resource" not in e]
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
