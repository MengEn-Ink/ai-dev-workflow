"""Check the published review paths using the actual site generator."""

import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "work-context" / "site"


class SiteReviewTest(unittest.TestCase):
    def test_review_routes_cross_link_to_cases_and_keep_legacy_urls(self):
        routes = ("review-java", "review-agent", "review-resume")
        home = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertTrue('data-review-resume' in home, "missing resume action")
        self.assertIn('href="review-library.html"', home)

        for route in routes:
            self.assertIn(f'href="{route}.html"', home)
            page = (SITE / f"{route}.html").read_text(encoding="utf-8")
            ids = re.findall(r'<article[^>]+id="([^"]+)"[^>]+data-review-item', page)
            self.assertGreaterEqual(len(ids), 5)
            self.assertEqual(len(set(ids)), len(ids))
            self.assertEqual(page.count("<summary>查看答题要点</summary>"), len(ids))
            for target, anchor in re.findall(r'href="(review-[\w-]+\.html)#([\w-]+)"', page):
                linked = (SITE / target).read_text(encoding="utf-8")
                self.assertIn(f'id="{anchor}"', linked)

        java, agent, resume = [(SITE / f"{route}.html").read_text(encoding="utf-8") for route in routes]
        self.assertIn('href="review-resume.html#customer-service"', java)
        self.assertIn('href="review-resume.html#deliveryai-eval"', agent)
        self.assertIn('href="review-java.html#redis"', resume)
        self.assertIn('href="review-agent.html#evaluation"', resume)
        for old in ("book", "evaluation-qa", "e2e-qa", "java-backend-interview-34", "java-interview-column-37"):
            self.assertTrue((SITE / f"{old}.html").is_file(), old)
