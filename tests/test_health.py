"""Unit tests for scripts/health.py Dependabot handling and LIVE URL coverage."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "health.py"
spec = importlib.util.spec_from_file_location("health", SCRIPT)
assert spec and spec.loader
health = importlib.util.module_from_spec(spec)
spec.loader.exec_module(health)


class _FakeResp:
    def __init__(self, status_code: int, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class TestHealthScript(unittest.TestCase):
    def test_dependabot_status_distinguishes_200_404_403(self) -> None:
        self.assertEqual(
            health.fetch_dependabot_alerts("joe-shenouda", "demo", getter=lambda *a, **kw: _FakeResp(200, [{"id": 1}, {"id": 2}])),
            (2, "ok"),
        )
        self.assertEqual(
            health.fetch_dependabot_alerts("joe-shenouda", "demo", getter=lambda *a, **kw: _FakeResp(404)),
            (0, "disabled"),
        )
        self.assertEqual(
            health.fetch_dependabot_alerts("joe-shenouda", "demo", getter=lambda *a, **kw: _FakeResp(403)),
            (None, "forbidden"),
        )

    def test_live_map_includes_all_ten_shenouda_nl_project_pages(self) -> None:
        expected = [
            "kestrelvault", "agent-airlock", "agent-ctxtop", "diffscope", "cistep",
            "ferrohttp", "evtxlens", "defenderskills", "pg-migration-skill",
            "clawdbot-moltbot-openclaw-detector",
        ]
        for slug in expected:
            self.assertEqual(health.LIVE.get(slug), f"https://www.shenouda.nl/{slug}/")

    def test_live_demo_set_matches_the_seventeen_coding_page_demos(self) -> None:
        expected = {
            "cloudchef", "Windows-Security-Checks", "osint-tools", "Interactive-Desktop-Environment",
            "IPTV-Viewer", "TerraNova", "Venice-API-Image-Generator2", "dots",
            "infinite-minecraft-html", "Secure-Password-Generator", "proxy-scraper", "joe-shenouda.github.io",
            "threat-actor-intelligence", "cti-directory", "api-discovery", "equal-earth-explorer", "free-alternative-atlas",
        }
        self.assertEqual(health.LIVE_DEMOS, expected)
        self.assertNotIn("kestrelvault", health.LIVE_DEMOS)

    def test_five_new_apps_are_monitored_with_their_live_demos(self) -> None:
        expected = {
            "threat-actor-intelligence": "https://www.shenouda.nl/threat-actor/",
            "cti-directory": "https://www.shenouda.nl/comparison/",
            "api-discovery": "https://www.shenouda.nl/api-directory/",
            "equal-earth-explorer": "https://www.shenouda.nl/equal-earth/",
            "free-alternative-atlas": "https://www.shenouda.nl/atlas/",
        }
        self.assertEqual(len(health.REPOS), 29)
        for repo, url in expected.items():
            self.assertIn(repo, health.REPOS)
            self.assertEqual(health.LIVE.get(repo), url)
            self.assertIn(repo, health.LIVE_DEMOS)

    def test_markdown_digest_surfaces_forbidden_alerts_cleanly(self) -> None:
        md, problems = health.build_markdown_digest(
            [
                {
                    "repo": "kestrelvault",
                    "latest_release": "v1.0.0",
                    "workflow_conclusion": "success",
                    "dependabot_open": None,
                    "dependabot_status": "forbidden",
                    "live_status": 200,
                }
            ]
        )
        self.assertEqual(problems, 0)
        self.assertIn("n/a (403)", md)
        self.assertIn("| 200 |", md)


if __name__ == "__main__":
    unittest.main()
