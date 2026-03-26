"""Calculate AI visibility score from parsed results."""

from dataclasses import dataclass, field
from core.parser import ParseResult


@dataclass
class EngineScore:
    engine: str
    engine_display: str
    score: float  # 0-100
    brand_mentioned: bool
    brand_url_cited: bool
    mention_count: int
    sentiment: str
    competitor_visibility: dict[str, int] = field(default_factory=dict)


@dataclass
class VisibilityReport:
    overall_score: float  # 0-100
    grade: str  # A, B, C, D, F
    engine_scores: list[EngineScore] = field(default_factory=list)
    total_mentions: int = 0
    total_citations: int = 0
    engines_with_mention: int = 0
    engines_total: int = 0
    top_competitors: list[dict] = field(default_factory=list)
    recommendations: list[dict] = field(default_factory=list)
    summary: str = ""


ENGINE_DISPLAY = {
    "chatgpt": "ChatGPT",
    "perplexity": "Perplexity",
    "claude": "Claude",
    "gemini": "Gemini",
}


def calculate_engine_score(results: list[ParseResult], engine: str) -> EngineScore:
    """Calculate score for a single AI engine based on all query results."""
    engine_results = [r for r in results if r.engine == engine]

    if not engine_results:
        return EngineScore(
            engine=engine,
            engine_display=ENGINE_DISPLAY.get(engine, engine),
            score=0,
            brand_mentioned=False,
            brand_url_cited=False,
            mention_count=0,
            sentiment="neutral",
        )

    total_queries = len(engine_results)
    queries_with_mention = sum(1 for r in engine_results if r.brand_mentioned)
    queries_with_citation = sum(1 for r in engine_results if r.brand_url_cited)
    total_mentions = sum(r.mention_count for r in engine_results)

    # Score components (0-100 each)
    # 1. Mention rate: % of queries where brand was mentioned
    mention_rate = (queries_with_mention / total_queries) * 100 if total_queries > 0 else 0

    # 2. Citation rate: % of queries where brand URL was cited
    citation_rate = (queries_with_citation / total_queries) * 100 if total_queries > 0 else 0

    # 3. Mention density: how many times mentioned per query (capped)
    avg_mentions = total_mentions / total_queries if total_queries > 0 else 0
    mention_density = min(avg_mentions / 3, 1.0) * 100  # 3+ mentions per query = 100

    # 4. Sentiment score
    sentiments = [r.overall_sentiment for r in engine_results if r.brand_mentioned]
    pos = sentiments.count("positive")
    neg = sentiments.count("negative")
    total_sent = len(sentiments)
    if total_sent > 0:
        sentiment_score = ((pos - neg) / total_sent + 1) / 2 * 100  # normalize to 0-100
    else:
        sentiment_score = 50  # neutral default

    # Weighted composite
    score = (
        mention_rate * 0.35
        + citation_rate * 0.30
        + mention_density * 0.20
        + sentiment_score * 0.15
    )

    # Aggregate competitor mentions
    comp_mentions = {}
    for r in engine_results:
        for comp, count in r.competitor_mentions.items():
            comp_mentions[comp] = comp_mentions.get(comp, 0) + count

    # Overall sentiment
    if pos > neg:
        overall_sent = "positive"
    elif neg > pos:
        overall_sent = "negative"
    else:
        overall_sent = "neutral"

    return EngineScore(
        engine=engine,
        engine_display=ENGINE_DISPLAY.get(engine, engine),
        score=round(score, 1),
        brand_mentioned=queries_with_mention > 0,
        brand_url_cited=queries_with_citation > 0,
        mention_count=total_mentions,
        sentiment=overall_sent,
        competitor_visibility=comp_mentions,
    )


def calculate_visibility_report(results: list[ParseResult]) -> VisibilityReport:
    """Calculate full visibility report from all parsed results."""
    engines = list(set(r.engine for r in results))

    engine_scores = [calculate_engine_score(results, engine) for engine in engines]
    engine_scores.sort(key=lambda x: x.score, reverse=True)

    # Overall score: average of engine scores (only engines with data)
    active_scores = [es for es in engine_scores if es.score > 0 or es.brand_mentioned]
    if active_scores:
        overall_score = sum(es.score for es in engine_scores) / len(engine_scores)
    else:
        overall_score = 0

    # Grade
    grade = _score_to_grade(overall_score)

    # Totals
    total_mentions = sum(es.mention_count for es in engine_scores)
    total_citations = sum(1 for es in engine_scores if es.brand_url_cited)
    engines_with_mention = sum(1 for es in engine_scores if es.brand_mentioned)

    # Top competitors across all engines
    all_competitors = {}
    for es in engine_scores:
        for comp, count in es.competitor_visibility.items():
            all_competitors[comp] = all_competitors.get(comp, 0) + count

    top_competitors = [
        {"name": name, "mentions": count}
        for name, count in sorted(all_competitors.items(), key=lambda x: x[1], reverse=True)
    ][:5]

    # Generate recommendations
    recommendations = _generate_recommendations(overall_score, engine_scores, results)

    # Summary text
    summary = _generate_summary(overall_score, grade, engines_with_mention, len(engines), total_mentions)

    return VisibilityReport(
        overall_score=round(overall_score, 1),
        grade=grade,
        engine_scores=engine_scores,
        total_mentions=total_mentions,
        total_citations=total_citations,
        engines_with_mention=engines_with_mention,
        engines_total=len(engines),
        top_competitors=top_competitors,
        recommendations=recommendations,
        summary=summary,
    )


def _score_to_grade(score: float) -> str:
    if score >= 80:
        return "A"
    elif score >= 60:
        return "B"
    elif score >= 40:
        return "C"
    elif score >= 20:
        return "D"
    return "F"


def _generate_summary(score: float, grade: str, engines_mentioned: int, engines_total: int, mentions: int) -> str:
    if score >= 80:
        return f"Excellent! Your brand has strong AI visibility (Grade {grade}). You're mentioned in {engines_mentioned}/{engines_total} AI engines with {mentions} total mentions."
    elif score >= 60:
        return f"Good visibility (Grade {grade}). Your brand appears in {engines_mentioned}/{engines_total} AI engines. There's room to improve citation rates."
    elif score >= 40:
        return f"Average visibility (Grade {grade}). You're mentioned in {engines_mentioned}/{engines_total} AI engines. Significant improvement opportunities exist."
    elif score >= 20:
        return f"Low visibility (Grade {grade}). Your brand only appears in {engines_mentioned}/{engines_total} AI engines. Immediate action needed."
    else:
        return f"Critical: Your brand is nearly invisible to AI search engines (Grade {grade}). AI engines don't mention your brand in relevant queries."


def _generate_recommendations(score: float, engine_scores: list[EngineScore], results: list[ParseResult]) -> list[dict]:
    recs = []

    # Check if brand is not mentioned at all
    any_mention = any(es.brand_mentioned for es in engine_scores)
    if not any_mention:
        recs.append({
            "priority": "critical",
            "title": "Your brand is invisible to AI",
            "description": "No AI engine mentions your brand. Create authoritative, well-structured content that AI models can reference.",
            "action": "Create comprehensive, factual content about your brand and industry on your website.",
        })

    # Check each engine
    for es in engine_scores:
        if not es.brand_mentioned:
            recs.append({
                "priority": "high",
                "title": f"Not visible on {es.engine_display}",
                "description": f"{es.engine_display} doesn't mention your brand in relevant queries.",
                "action": f"Optimize content structure for {es.engine_display}'s citation patterns.",
            })

    # No URL citations
    any_citation = any(es.brand_url_cited for es in engine_scores)
    if any_mention and not any_citation:
        recs.append({
            "priority": "high",
            "title": "Brand mentioned but never linked",
            "description": "AI engines mention your brand name but don't cite your website URL.",
            "action": "Add structured data (Schema.org), improve site authority, and ensure content is crawlable by AI bots.",
        })

    # Negative sentiment
    neg_engines = [es for es in engine_scores if es.sentiment == "negative"]
    if neg_engines:
        names = ", ".join(es.engine_display for es in neg_engines)
        recs.append({
            "priority": "medium",
            "title": "Negative sentiment detected",
            "description": f"Your brand has negative sentiment on: {names}",
            "action": "Address negative perceptions by publishing positive case studies, reviews, and testimonials.",
        })

    # Competitor dominance
    for es in engine_scores:
        if es.competitor_visibility:
            top_comp = max(es.competitor_visibility, key=es.competitor_visibility.get)
            comp_count = es.competitor_visibility[top_comp]
            if comp_count > es.mention_count:
                recs.append({
                    "priority": "medium",
                    "title": f"Competitor '{top_comp}' dominates on {es.engine_display}",
                    "description": f"{top_comp} is mentioned {comp_count}x vs your {es.mention_count}x on {es.engine_display}.",
                    "action": f"Create comparison content and highlight your advantages over {top_comp}.",
                })

    # General recommendations if score is low
    if score < 50:
        recs.append({
            "priority": "medium",
            "title": "Add llms.txt to your website",
            "description": "llms.txt is a new standard that helps AI models understand your site better.",
            "action": "Create a /llms.txt file with a structured summary of your brand, products, and key content.",
        })
        recs.append({
            "priority": "medium",
            "title": "Improve structured data",
            "description": "Schema.org markup helps AI engines extract and cite your content.",
            "action": "Add Organization, FAQ, Product, and Article schema to relevant pages.",
        })

    # Sort by priority
    priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    recs.sort(key=lambda r: priority_order.get(r["priority"], 99))

    return recs
