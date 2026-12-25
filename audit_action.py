#!/usr/bin/env python3
"""Zero-dependency GitHub Action auditing AI Search & /llms.txt readiness."""
from __future__ import annotations

import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

USER_AGENT = "Mozilla/5.0 (compatible; FLabs-AISearch-Action/1.0; +https://github.com/fungfungfung/flabs-ai-search-audit-action)"
AI_BOTS = ("GPTBot", "ClaudeBot", "PerplexityBot", "OAI-SearchBot")

LLMS_GEN_URL = "https://eu-compliance-suite-api-w9d7.vercel.app/llms-gen"
SITE_AUDIT_URL = "https://eu-compliance-suite-api-w9d7.vercel.app/site-audit"
APIFY_ACTOR_URL = "https://apify.com/deft_pumice/ai-search-llms-auditor"


def _normalize_origin(raw_url: str) -> tuple[str, str]:
    url = raw_url.strip()
    if "://" not in url:
        url = f"https://{url}"
    parsed = urllib.parse.urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    return url, origin


def _fetch_text(url: str, timeout: int = 10) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(512_000)
            return resp.getcode() or 200, raw.decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except Exception:
        return 0, ""


def _parse_robots_ai_bots(robots_txt: str) -> dict[str, bool]:
    """Return True if bot is allowed to crawl '/', False if explicitly disallowed."""
    rules: dict[str, list[str]] = {}
    current_agents: list[str] = []
    for raw in robots_txt.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, val = [p.strip() for p in line.split(":", 1)]
        kl = key.lower()
        if kl == "user-agent":
            if current_agents and any(rules.get(a) for a in current_agents):
                current_agents = []
            agent = val.lower()
            current_agents.append(agent)
            rules.setdefault(agent, [])
        elif kl in ("disallow", "allow") and current_agents:
            for a in current_agents:
                rules.setdefault(a, []).append(f"{kl}:{val}")

    def _is_allowed(bot: str) -> bool:
        bl = bot.lower()
        matched = rules.get(bl) if bl in rules else rules.get("*", [])
        if not matched:
            return True
        if any(r == "allow:/" for r in matched):
            return True
        if any(r == "disallow:/" for r in matched):
            return False
        return True

    return {bot: _is_allowed(bot) for bot in AI_BOTS}


def score_site_parts(
    url: str,
    home_html: str,
    llms_status: int,
    llms_txt: str,
    robots_txt: str,
    sitemap_status: int,
    sitemap_xml: str,
) -> dict[str, Any]:
    """Pure scoring function (0-100) for easy unit testing."""
    score = 0
    checks: list[dict[str, str]] = []

    # 1. /llms.txt presence & markdown link count (30 pts)
    md_links = re.findall(r"\[[^\]]+\]\(https?://[^)]+\)", llms_txt) if llms_status == 200 else []
    has_llms = llms_status == 200 and len(llms_txt.strip()) >= 20
    if has_llms:
        pts = 30 if len(md_links) >= 3 else (22 if len(md_links) >= 1 else 15)
        score += pts
        checks.append({"check": "/llms.txt", "status": "PASS", "detail": f"HTTP 200, {len(md_links)} link(s) (+{pts}/30)"})
    else:
        checks.append({"check": "/llms.txt", "status": "FAIL", "detail": f"Missing or empty (HTTP {llms_status}) (+0/30)"})

    # 2. /robots.txt AI crawler permissions (25 pts)
    bot_matrix = _parse_robots_ai_bots(robots_txt)
    allowed_count = sum(1 for v in bot_matrix.values() if v)
    bot_pts = round(25 * allowed_count / len(AI_BOTS))
    score += bot_pts
    blocked = [b for b, ok in bot_matrix.items() if not ok]
    checks.append({
        "check": "AI Crawlers (robots.txt)",
        "status": "PASS" if allowed_count == len(AI_BOTS) else ("WARN" if allowed_count > 0 else "FAIL"),
        "detail": f"{allowed_count}/{len(AI_BOTS)} allowed" + (f" (blocked: {', '.join(blocked)})" if blocked else "") + f" (+{bot_pts}/25)",
    })

    # 3. /sitemap.xml valid XML (15 pts)
    sitemap_ok = False
    if sitemap_status == 200 and sitemap_xml.strip():
        try:
            ET.fromstring(sitemap_xml)
            sitemap_ok = True
        except ET.ParseError:
            sitemap_ok = False
    if sitemap_ok:
        score += 15
        checks.append({"check": "/sitemap.xml", "status": "PASS", "detail": "Valid XML sitemap (+15/15)"})
    else:
        checks.append({"check": "/sitemap.xml", "status": "FAIL", "detail": f"Missing or invalid XML (HTTP {sitemap_status}) (+0/15)"})

    # 4. JSON-LD / title / meta description / OG tags (30 pts)
    meta_pts = 0
    found_tags: list[str] = []
    if re.search(r"<title[^>]*>[^<]+</title>", home_html, re.I):
        meta_pts += 6; found_tags.append("title")
    if re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\'][^"\']+["\']', home_html, re.I) or re.search(r'<meta[^>]+content=["\'][^"\']+["\'][^>]+name=["\']description["\']', home_html, re.I):
        meta_pts += 7; found_tags.append("description")
    if re.search(r'<meta[^>]+property=["\']og:title["\']', home_html, re.I):
        meta_pts += 7; found_tags.append("og:title")
    if re.search(r'application/ld\+json', home_html, re.I):
        meta_pts += 10; found_tags.append("JSON-LD")
    score += meta_pts
    checks.append({
        "check": "Structured Metadata",
        "status": "PASS" if meta_pts >= 23 else ("WARN" if meta_pts >= 13 else "FAIL"),
        "detail": f"Found: {', '.join(found_tags) if found_tags else 'none'} (+{meta_pts}/30)",
    })

    grade = "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 65 else "D" if score >= 50 else "F"
    return {
        "url": url,
        "score": score,
        "grade": grade,
        "has_llms_txt": has_llms,
        "llms_link_count": len(md_links),
        "ai_bots": bot_matrix,
        "sitemap_valid": sitemap_ok,
        "checks": checks,
    }


def render_markdown_summary(result: dict[str, Any]) -> str:
    rows = "\n".join(
        f"| {c['check']} | {c['status']} | {c['detail']} |" for c in result["checks"]
    )
    return (
        f"## F Labs AI Search & `/llms.txt` Audit\n\n"
        f"- **Target**: `{result['url']}`\n"
        f"- **AI Search Readiness Score**: **{result['score']}/100 (Grade {result['grade']})**\n"
        f"- **Valid `/llms.txt`**: `{str(result['has_llms_txt']).lower()}`\n\n"
        f"| Check | Status | Detail |\n"
        f"| --- | --- | --- |\n"
        f"{rows}\n\n"
        f"### Next Steps\n"
        f"- Auto-generate `/llms.txt` free: {LLMS_GEN_URL}\n"
        f"- Full 5-in-1 Web Audit (Schema, Headers, WCAG, EU): {SITE_AUDIT_URL}\n"
        f"- Batch scan 500+ URLs via API/MCP ($0.01/site): {APIFY_ACTOR_URL}\n"
    )


def evaluate_exit_code(score: int, min_score: int, fail_on_error: bool) -> int:
    if fail_on_error and score < min_score:
        return 1
    return 0


def main() -> int:
    raw_url = os.environ.get("INPUT_URL", "").strip()
    if not raw_url:
        print("Error: INPUT_URL is required.", file=sys.stderr)
        return 2
    min_score = int(os.environ.get("INPUT_MIN_SCORE", "60") or "60")
    fail_on_error = os.environ.get("INPUT_FAIL_ON_ERROR", "false").strip().lower() == "true"

    url, origin = _normalize_origin(raw_url)
    _, home_html = _fetch_text(url)
    llms_status, llms_txt = _fetch_text(f"{origin}/llms.txt")
    _, robots_txt = _fetch_text(f"{origin}/robots.txt")
    sm_status, sm_xml = _fetch_text(f"{origin}/sitemap.xml")

    result = score_site_parts(url, home_html, llms_status, llms_txt, robots_txt, sm_status, sm_xml)
    summary_md = render_markdown_summary(result)
    print(summary_md)

    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write(f"score={result['score']}\n")
            f.write(f"grade={result['grade']}\n")
            f.write(f"has-llms-txt={str(result['has_llms_txt']).lower()}\n")

    gh_sum = os.environ.get("GITHUB_STEP_SUMMARY")
    if gh_sum:
        with open(gh_sum, "a", encoding="utf-8") as f:
            f.write(summary_md + "\n")

    code = evaluate_exit_code(result["score"], min_score, fail_on_error)
    if code != 0:
        print(f"Score {result['score']} is below min-score {min_score}.", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
