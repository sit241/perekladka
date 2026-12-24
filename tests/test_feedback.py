from pathlib import Path
import unittest
from urllib.parse import urlparse, parse_qs
from xml.etree import ElementTree

from feedback import VERSION, issue_url


ROOT = Path(__file__).resolve().parents[1]


class FeedbackTests(unittest.TestCase):
    def test_only_template_and_version(self):
        for kind in ("bug", "question"):
            link = urlparse(issue_url(kind))
            self.assertEqual(link.scheme, "https")
            self.assertEqual(link.netloc, "github.com")
            self.assertEqual(link.path, "/sit241/perekladka/issues/new")
            self.assertEqual(parse_qs(link.query, keep_blank_values=True),
                             {"template": [kind + ".yml"], "version": [VERSION]})
            form = ROOT / ".github" / "ISSUE_TEMPLATE" / (kind + ".yml")
            self.assertIn("id: version", form.read_text())

    def test_reject_unknown_forms(self):
        with self.assertRaises(KeyError):
            issue_url("bug&body=anything")

    def test_package_version(self):
        self.assertEqual(ElementTree.parse(ROOT / "perekladka.xml").findtext("version"), VERSION)
        build = (ROOT / "build.sh").read_text()
        self.assertIn(f"Version: {VERSION}\n", build)
        self.assertIn(f"ibus-perekladka_{VERSION}_all.deb", build)
