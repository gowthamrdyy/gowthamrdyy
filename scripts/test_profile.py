"""Run from the repo root with python -m unittest discover -s scripts -v."""
import datetime as dt
import json
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import generate as profile


def fixture(counts):
    start = dt.date(2026, 1, 4)
    return dict(days=[((start + dt.timedelta(days=i)).isoformat(), n)
                      for i, n in enumerate(counts)], public_repositories=3,
                stars_on_owned_repositories=1, followers=2,
                primary_language_repo_counts={"Python": 1})


class ProfileTests(unittest.TestCase):
    def test_calendar(self):
        parser = profile.Calendar()
        parser.feed('''<table><tr>
            <td id="a" data-x="2" data-date="2026-01-04"></td>
            <td data-date="2026-01-05" id="b"></td>
            <td data-date="2026-01-06" id="c"></td>
            </tr></table>
            <tool-tip for="b">1 contribution on Monday</tool-tip>
            <tool-tip for="a">No contributions</tool-tip>
            <tool-tip for="c"><b>1,234</b> contributions</tool-tip>''')
        self.assertEqual([n for _, n in parser.days()], [0, 1, 1234])

    def test_reject_partial_calendar(self):
        parser = profile.Calendar()
        parser.feed('<td data-date="2026-01-05" id="x"></td>')
        with self.assertRaises(ValueError):
            parser.days()
        for size in (0, 300, 372):
            with self.assertRaises(ValueError):
                profile.summarize(fixture([0] * size))
        bad = fixture([1] * 369)
        bad["days"].pop(30)
        with self.assertRaises(ValueError):
            profile.summarize(bad)

    def test_only_owned_public_stars_and_languages(self):
        batch = [dict(id=i, fork=i == 1, private=i == 2, language="Python", stargazers_count=9)
                 for i in range(3)]
        with patch.object(profile, "fetch", side_effect=[
                "", '{"public_repos":2,"followers":1}', json.dumps(batch)]):
            raw = profile.collect()
        self.assertEqual(raw["stars_on_owned_repositories"], 9)
        self.assertEqual(raw["primary_language_repo_counts"], {"Python": 1})

    def test_streak_and_window(self):
        data = fixture([1]*10 + [0]*350 + [0, 1, 2, 3, 0])
        result = profile.summarize(data)
        self.assertEqual(result["active_days"], 13)
        self.assertEqual(result["current_streak"], 3)
        self.assertEqual(result["longest_streak_in_period"], 10)
        self.assertEqual(result["last_30_days"], 6)
        self.assertEqual(result["contributions"], 16)
        data["days"][-2] = (data["days"][-2][0], 0)
        self.assertEqual(profile.summarize(data)["current_streak"], 0)

    def test_render(self):
        base = "intro\n<!-- activity:start -->\n<!-- activity:end -->\nfooter"
        for counts in ([0]*365, [1]*371, [0]*367 + [253]):
            info = profile.summarize(fixture(counts))
            files = profile.render(info, base)
            self.assertTrue(files["README.md"].startswith("intro\n"))
            self.assertTrue(files["README.md"].endswith("\nfooter"))
            self.assertEqual(files, profile.render(info, files["README.md"]))
            for name, content in files.items():
                if not name.endswith(".svg"):
                    continue
                ElementTree.fromstring(content)
                self.assertIn("prefers-reduced-motion", content)
                self.assertNotIn("<script", content)
                if "dashboard" in name:
                    self.assertEqual(content.count('class="sample day'), 30)

    def test_refuse_missing_markers(self):
        with self.assertRaises(ValueError):
            profile.render(profile.summarize(fixture([0]*371)), "Keep my intro")


if __name__ == "__main__":
    unittest.main()
