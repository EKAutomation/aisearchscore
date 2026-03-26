"""Parse AI responses to extract citations, mentions, and sentiment."""

import re
from dataclasses import dataclass, field


@dataclass
class Citation:
    mention_type: str  # 'citation_url', 'brand_mention', 'competitor_mention'
    matched_text: str
    url_found: str | None
    position: int
    sentiment: str  # 'positive', 'neutral', 'negative'
    is_own_brand: bool
    competitor_name: str | None
    context_snippet: str


@dataclass
class ParseResult:
    engine: str
    prompt: str
    response_text: str
    citations: list[Citation] = field(default_factory=list)
    brand_mentioned: bool = False
    brand_url_cited: bool = False
    mention_count: int = 0
    competitor_mentions: dict[str, int] = field(default_factory=dict)
    overall_sentiment: str = "neutral"


POSITIVE_WORDS = {
    "best", "excellent", "great", "recommended", "popular", "leading", "top",
    "innovative", "reliable", "powerful", "outstanding", "preferred", "trusted",
    "superior", "remarkable", "impressive", "exceptional", "ideal", "perfect",
    "standout", "noteworthy", "highly rated", "well-known", "reputable",
}

NEGATIVE_WORDS = {
    "worst", "avoid", "limited", "expensive", "lacking", "outdated", "poor",
    "complex", "difficult", "unreliable", "slow", "buggy", "disappointing",
    "mediocre", "overpriced", "basic", "weak", "problematic", "frustrating",
}


class AIResponseParser:
    """Parse AI engine responses for brand visibility signals."""

    def __init__(
        self,
        brand_name: str,
        domain: str,
        brand_aliases: list[str] | None = None,
        competitors: list[dict] | None = None,
    ):
        self.brand_name = brand_name
        self.domain = self._clean_domain(domain)
        self.brand_aliases = brand_aliases or []
        self.competitors = competitors or []

        # Build brand regex pattern
        brand_terms = [re.escape(brand_name)] + [re.escape(a) for a in self.brand_aliases]
        self.brand_pattern = re.compile(
            r"\b(" + "|".join(brand_terms) + r")\b", re.IGNORECASE
        )

        # URL pattern
        self.url_pattern = re.compile(
            r"https?://[^\s\)\]\,\"\'<>]+", re.IGNORECASE
        )

        # Competitor patterns
        self.competitor_patterns = {}
        for comp in self.competitors:
            name = comp.get("name", "")
            if name:
                self.competitor_patterns[name] = re.compile(
                    r"\b" + re.escape(name) + r"\b", re.IGNORECASE
                )

    def _clean_domain(self, domain: str) -> str:
        """Remove protocol and www from domain."""
        domain = domain.lower().strip()
        domain = re.sub(r"^https?://", "", domain)
        domain = re.sub(r"^www\.", "", domain)
        domain = domain.rstrip("/")
        return domain

    def parse(self, engine: str, prompt: str, response_text: str) -> ParseResult:
        """Parse an AI response and extract all visibility signals."""
        result = ParseResult(
            engine=engine,
            prompt=prompt,
            response_text=response_text,
        )

        if not response_text:
            return result

        position_counter = 0

        # 1. Find URL citations
        for match in self.url_pattern.finditer(response_text):
            url = match.group(0).rstrip(".")
            position_counter += 1
            is_own = self.domain in url.lower()
            comp_name = self._match_competitor_url(url)
            context = self._extract_context(response_text, match.start(), 150)
            sentiment = self._analyze_sentiment(context)

            citation = Citation(
                mention_type="citation_url",
                matched_text=url,
                url_found=url,
                position=position_counter,
                sentiment=sentiment,
                is_own_brand=is_own,
                competitor_name=comp_name,
                context_snippet=context,
            )
            result.citations.append(citation)

            if is_own:
                result.brand_url_cited = True

        # 2. Find brand name mentions
        for match in self.brand_pattern.finditer(response_text):
            position_counter += 1
            context = self._extract_context(response_text, match.start(), 150)
            sentiment = self._analyze_sentiment(context)

            citation = Citation(
                mention_type="brand_mention",
                matched_text=match.group(0),
                url_found=None,
                position=position_counter,
                sentiment=sentiment,
                is_own_brand=True,
                competitor_name=None,
                context_snippet=context,
            )
            result.citations.append(citation)
            result.mention_count += 1

        result.brand_mentioned = result.mention_count > 0

        # 3. Find competitor mentions
        for comp_name, pattern in self.competitor_patterns.items():
            count = len(pattern.findall(response_text))
            if count > 0:
                result.competitor_mentions[comp_name] = count
                for match in pattern.finditer(response_text):
                    position_counter += 1
                    context = self._extract_context(response_text, match.start(), 150)
                    sentiment = self._analyze_sentiment(context)

                    citation = Citation(
                        mention_type="competitor_mention",
                        matched_text=match.group(0),
                        url_found=None,
                        position=position_counter,
                        sentiment=sentiment,
                        is_own_brand=False,
                        competitor_name=comp_name,
                        context_snippet=context,
                    )
                    result.citations.append(citation)

        # 4. Overall sentiment for brand
        brand_citations = [c for c in result.citations if c.is_own_brand]
        if brand_citations:
            sentiments = [c.sentiment for c in brand_citations]
            pos = sentiments.count("positive")
            neg = sentiments.count("negative")
            if pos > neg:
                result.overall_sentiment = "positive"
            elif neg > pos:
                result.overall_sentiment = "negative"
            else:
                result.overall_sentiment = "neutral"

        return result

    def _analyze_sentiment(self, context: str) -> str:
        """Rule-based sentiment analysis on context snippet."""
        ctx_lower = context.lower()
        pos = sum(1 for w in POSITIVE_WORDS if w in ctx_lower)
        neg = sum(1 for w in NEGATIVE_WORDS if w in ctx_lower)
        if pos > neg:
            return "positive"
        elif neg > pos:
            return "negative"
        return "neutral"

    def _extract_context(self, text: str, pos: int, window: int) -> str:
        """Extract surrounding text for context."""
        start = max(0, pos - window)
        end = min(len(text), pos + window)
        return text[start:end].strip()

    def _match_competitor_url(self, url: str) -> str | None:
        """Check if a URL belongs to a competitor."""
        url_lower = url.lower()
        for comp in self.competitors:
            domain = comp.get("domain", "")
            if domain and domain.lower() in url_lower:
                return comp["name"]
        return None
