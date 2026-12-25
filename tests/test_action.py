"""Unit tests for F Labs AI Search & llms.txt GitHub Action."""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audit_action import evaluate_exit_code, render_markdown_summary, score_site_parts


class TestAISearchAction(unittest.TestCase):
    def test_high_scoring_site(self) -> None:
        html = (
            '<html><head><title>Acme AI</title>'
            '<meta name="description" content="Great docs">'
            '<meta property="og:title" content="Acme AI">'
            '<script type="application/ld+json">{"@type":"Organization"}</script>'
            '</head></html>'
        )
        llms = (
            "# Acme AI\n"
            "- [Docs](https://acme.ai/docs)\n"
            "- [API](https://acme.ai/api)\n"
            "- [Pricing](https://acme.ai/pricing)\n"
        )
        robots = "User-agent: *\nAllow: /\nSitemap: https://acme.ai/sitemap.xml\n"
        sitemap = '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://acme.ai/</loc></url></urlset>'
        res = score_site_parts("https://acme.ai", html, 200, llms, robots, 200, sitemap)
        self.assertEqual(res["score"], 100)
        self.assertEqual(res["grade"], "A")
        self.assertTrue(res["has_llms_txt"])

        md = render_markdown_summary(res)
        self.assertIn("https://eu-compliance-suite-api-w9d7.vercel.app/llms-gen", md)
        self.assertIn("https://eu-compliance-suite-api-w9d7.vercel.app/site-audit", md)
        self.assertIn("https://apify.com/deft_pumice/ai-search-llms-auditor", md)

    def test_missing_everything_and_blocked_bots(self) -> None:
        robots = "User-agent: GPTBot\nDisallow: /\n\nUser-agent: ClaudeBot\nDisallow: /\n"
        res = score_site_parts("https://closed.example", "<html></html>", 404, "", robots, 404, "")
        self.assertFalse(res["has_llms_txt"])
        self.assertFalse(res["ai_bots"]["GPTBot"])
        self.assertFalse(res["ai_bots"]["ClaudeBot"])
        self.assertTrue(res["ai_bots"]["PerplexityBot"])
        self.assertLess(res["score"], 20)
        self.assertEqual(res["grade"], "F")

    def test_min_score_threshold(self) -> None:
        self.assertEqual(evaluate_exit_code(45, 60, False), 0)
        self.assertEqual(evaluate_exit_code(45, 60, True), 1)
        self.assertEqual(evaluate_exit_code(60, 60, True), 0)


if __name__ == "__main__":
    unittest.main()
