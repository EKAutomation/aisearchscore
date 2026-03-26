"""Basic site crawler to check AI-readiness signals."""

import httpx
import re
from dataclasses import dataclass, field
from bs4 import BeautifulSoup


@dataclass
class AuditResult:
    url: str
    reachable: bool = False
    status_code: int = 0
    has_schema_org: bool = False
    schema_types: list[str] = field(default_factory=list)
    has_llms_txt: bool = False
    llms_txt_content: str = ""
    has_robots_txt: bool = False
    ai_bots_allowed: bool = True
    has_sitemap: bool = False
    has_meta_description: bool = False
    meta_description: str = ""
    has_og_tags: bool = False
    has_author: bool = False
    heading_structure: dict = field(default_factory=dict)
    word_count: int = 0
    title: str = ""
    audit_score: float = 0.0
    issues: list[dict] = field(default_factory=list)


async def audit_site(url: str) -> AuditResult:
    """Run a quick AI-readiness audit on a website."""
    result = AuditResult(url=url)

    # Normalize URL
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"

    base_url = re.match(r"(https?://[^/]+)", url)
    if not base_url:
        result.issues.append({"severity": "critical", "message": "Invalid URL format"})
        return result

    base = base_url.group(1)

    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        # 1. Check main page
        try:
            resp = await client.get(url, headers={"User-Agent": "AISearchScore Bot/1.0"})
            result.reachable = True
            result.status_code = resp.status_code

            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "lxml")
                _analyze_html(soup, result)
        except Exception as e:
            result.issues.append({"severity": "critical", "message": f"Cannot reach site: {str(e)}"})
            return result

        # 2. Check llms.txt
        try:
            resp = await client.get(f"{base}/llms.txt")
            if resp.status_code == 200 and len(resp.text.strip()) > 10:
                result.has_llms_txt = True
                result.llms_txt_content = resp.text[:500]
        except Exception:
            pass

        # 3. Check robots.txt
        try:
            resp = await client.get(f"{base}/robots.txt")
            if resp.status_code == 200:
                result.has_robots_txt = True
                robots = resp.text.lower()
                # Check if AI bots are blocked
                ai_bots = ["gptbot", "claudebot", "perplexitybot", "google-extended", "anthropic"]
                for bot in ai_bots:
                    if bot in robots and "disallow: /" in robots:
                        result.ai_bots_allowed = False
                        result.issues.append({
                            "severity": "high",
                            "message": f"AI bot '{bot}' may be blocked in robots.txt",
                        })
        except Exception:
            pass

        # 4. Check sitemap
        try:
            resp = await client.get(f"{base}/sitemap.xml")
            if resp.status_code == 200 and "urlset" in resp.text.lower():
                result.has_sitemap = True
        except Exception:
            pass

    # Calculate audit score
    result.audit_score = _calculate_audit_score(result)

    return result


def _analyze_html(soup: BeautifulSoup, result: AuditResult):
    """Analyze HTML content for AI-readiness signals."""
    # Title
    title_tag = soup.find("title")
    if title_tag:
        result.title = title_tag.get_text(strip=True)

    # Meta description
    meta_desc = soup.find("meta", attrs={"name": "description"})
    if meta_desc and meta_desc.get("content"):
        result.has_meta_description = True
        result.meta_description = meta_desc["content"]

    # Open Graph tags
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title:
        result.has_og_tags = True

    # Schema.org (JSON-LD)
    schemas = soup.find_all("script", {"type": "application/ld+json"})
    if schemas:
        result.has_schema_org = True
        for schema in schemas:
            try:
                import json
                data = json.loads(schema.string)
                if isinstance(data, dict) and "@type" in data:
                    result.schema_types.append(data["@type"])
                elif isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and "@type" in item:
                            result.schema_types.append(item["@type"])
            except Exception:
                pass

    # Author
    author_meta = soup.find("meta", attrs={"name": "author"})
    author_tag = soup.find(class_=re.compile(r"author", re.I))
    author_rel = soup.find("a", attrs={"rel": "author"})
    if author_meta or author_tag or author_rel:
        result.has_author = True

    # Headings
    headings = {}
    for level in range(1, 4):
        tags = soup.find_all(f"h{level}")
        if tags:
            headings[f"h{level}"] = [tag.get_text(strip=True)[:100] for tag in tags[:5]]
    result.heading_structure = headings

    # Word count (approximate)
    text = soup.get_text(separator=" ", strip=True)
    result.word_count = len(text.split())

    # Generate issues
    if not result.has_meta_description:
        result.issues.append({"severity": "medium", "message": "Missing meta description"})

    if not result.has_schema_org:
        result.issues.append({"severity": "high", "message": "No Schema.org structured data found"})

    if not result.has_og_tags:
        result.issues.append({"severity": "low", "message": "Missing Open Graph meta tags"})

    if "h1" not in result.heading_structure:
        result.issues.append({"severity": "medium", "message": "No H1 heading found"})

    if result.word_count < 300:
        result.issues.append({"severity": "medium", "message": f"Thin content ({result.word_count} words). AI engines prefer comprehensive content."})

    if not result.has_author:
        result.issues.append({"severity": "low", "message": "No author information found (E-E-A-T signal)"})


def _calculate_audit_score(result: AuditResult) -> float:
    """Calculate audit score (0-100) based on AI-readiness factors."""
    if not result.reachable:
        return 0

    score = 0
    max_score = 100

    # Reachable (10 pts)
    score += 10

    # Schema.org (20 pts)
    if result.has_schema_org:
        score += 15
        if len(result.schema_types) >= 2:
            score += 5

    # llms.txt (15 pts)
    if result.has_llms_txt:
        score += 15

    # robots.txt allows AI bots (10 pts)
    if result.has_robots_txt and result.ai_bots_allowed:
        score += 10
    elif not result.has_robots_txt:
        score += 5  # no robots.txt = bots allowed by default

    # Sitemap (5 pts)
    if result.has_sitemap:
        score += 5

    # Meta description (10 pts)
    if result.has_meta_description:
        score += 10

    # OG tags (5 pts)
    if result.has_og_tags:
        score += 5

    # Heading structure (10 pts)
    if "h1" in result.heading_structure:
        score += 5
    if "h2" in result.heading_structure:
        score += 5

    # Content depth (10 pts)
    if result.word_count >= 1000:
        score += 10
    elif result.word_count >= 500:
        score += 7
    elif result.word_count >= 300:
        score += 4

    # Author (5 pts)
    if result.has_author:
        score += 5

    return min(score, max_score)
