"""AISearchScore - Free AI Search Visibility Analyzer"""

import streamlit as st
import asyncio
import json
import time
from config import PROMPT_TEMPLATES, AI_ENGINES
from core.ai_client import query_all_engines, AIResponse
from core.parser import AIResponseParser, ParseResult
from core.scorer import calculate_visibility_report, VisibilityReport
from core.crawler import audit_site, AuditResult

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="AISearchScore - AI Search Visibility Analyzer",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    /* Hero section */
    .hero-title {
        font-size: 3rem;
        font-weight: 800;
        background: linear-gradient(135deg, #4F46E5, #7C3AED, #EC4899);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center;
        margin-bottom: 0;
    }
    .hero-subtitle {
        font-size: 1.25rem;
        color: #94A3B8;
        text-align: center;
        margin-top: 0.5rem;
        margin-bottom: 2rem;
    }

    /* Score card */
    .score-card {
        background: linear-gradient(135deg, #1E293B, #334155);
        border-radius: 16px;
        padding: 2rem;
        text-align: center;
        border: 1px solid #475569;
    }
    .score-big {
        font-size: 4rem;
        font-weight: 800;
        margin: 0;
    }
    .score-label {
        font-size: 0.9rem;
        color: #94A3B8;
        text-transform: uppercase;
        letter-spacing: 0.1em;
    }
    .grade-A { color: #22C55E; }
    .grade-B { color: #84CC16; }
    .grade-C { color: #EAB308; }
    .grade-D { color: #F97316; }
    .grade-F { color: #EF4444; }

    /* Engine cards */
    .engine-card {
        background: #1E293B;
        border-radius: 12px;
        padding: 1.25rem;
        border: 1px solid #334155;
        margin-bottom: 0.5rem;
    }

    /* Priority badges */
    .badge-critical { background: #EF4444; color: white; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; font-weight: 600; }
    .badge-high { background: #F97316; color: white; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; font-weight: 600; }
    .badge-medium { background: #EAB308; color: #1E293B; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; font-weight: 600; }
    .badge-low { background: #94A3B8; color: #1E293B; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; font-weight: 600; }

    /* CTA */
    .cta-box {
        background: linear-gradient(135deg, #4F46E5, #7C3AED);
        border-radius: 16px;
        padding: 2rem;
        text-align: center;
        margin-top: 2rem;
    }

    /* Hide streamlit defaults */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    .stDeployButton {display: none;}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------
def get_grade_color(grade: str) -> str:
    colors = {"A": "#22C55E", "B": "#84CC16", "C": "#EAB308", "D": "#F97316", "F": "#EF4444"}
    return colors.get(grade, "#94A3B8")


def get_priority_badge(priority: str) -> str:
    return f'<span class="badge-{priority}">{priority.upper()}</span>'


def run_async(coro):
    """Run async function in Streamlit."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _generate_demo_results(parser, keywords):
    """Generate realistic demo results when no API keys are configured."""
    brand = parser.brand_name
    domain = parser.domain

    demo_responses = {
        "chatgpt": (
            "Based on my knowledge, here are some top recommendations for {keyword}. "
            + f"{brand} (https://{domain}) is a popular choice known for its ease of use and great developer experience. "
            + f"It's particularly recommended for data science teams. Other excellent options include Gradio and Dash. "
            + f"{brand} stands out for its simplicity and rapid prototyping capabilities."
        ),
        "perplexity": (
            "According to recent sources, the top options for {keyword} include "
            + f"{brand}, which is widely regarded as one of the best tools in this category. Sources: https://{domain}. "
            + f"Users praise {brand} for its intuitive API and active community."
        ),
        "claude": (
            "When looking at {keyword}, there are several excellent options. "
            + f"The market leader in this space is arguably {brand}, which offers a streamlined experience. "
            + "However, alternatives like Gradio and Panel also have their strengths depending on your use case."
        ),
        "gemini": (
            "For {keyword}, users typically consider factors like pricing, features, and ease of use. "
            + f"{brand} is frequently mentioned as a top choice, especially for data applications. "
            + f"Visit https://{domain} to learn more. The landscape includes both established players and newer alternatives."
        ),
    }

    results = []
    for keyword in keywords:
        for engine, template in demo_responses.items():
            response = template.format(keyword=keyword)
            result = parser.parse(engine, f"What are the best {keyword}?", response)
            results.append(result)

    return results


# ---------------------------------------------------------------------------
# Hero Section
# ---------------------------------------------------------------------------
st.markdown('<h1 class="hero-title">AISearchScore</h1>', unsafe_allow_html=True)
st.markdown(
    '<p class="hero-subtitle">Discover how visible your brand is in AI search engines.<br>'
    'Get your free AI visibility score in 60 seconds.</p>',
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Input Form (no st.form — using session_state for reliability)
# ---------------------------------------------------------------------------
col1, col2 = st.columns([1, 1])

with col1:
    url = st.text_input(
        "Website URL",
        placeholder="example.com",
        help="Enter your website domain (e.g., example.com)",
        key="url_input",
    )

with col2:
    brand_name = st.text_input(
        "Brand Name",
        placeholder="Your Brand",
        help="The brand name AI engines should mention",
        key="brand_input",
    )

with st.expander("Advanced Settings (Optional)"):
    adv_col1, adv_col2 = st.columns(2)
    with adv_col1:
        keywords_input = st.text_area(
            "Keywords (one per line)",
            placeholder="best project management tools\nproject management software for startups\ntop task management apps",
            height=100,
            help="Keywords that potential customers search for",
            key="keywords_input",
        )
    with adv_col2:
        competitors_input = st.text_area(
            "Competitors (name:domain, one per line)",
            placeholder="Asana:asana.com\nMonday:monday.com\nTrello:trello.com",
            height=100,
            help="Competitor names and domains for comparison",
            key="competitors_input",
        )

analyze_btn = st.button("🔍 Analyze My AI Visibility", type="primary", use_container_width=True)

# ---------------------------------------------------------------------------
# Analysis Logic
# ---------------------------------------------------------------------------
if analyze_btn:
    if not url or not brand_name:
        st.error("Please enter both a website URL and brand name.")
        st.stop()

    # Parse inputs
    keywords = [k.strip() for k in keywords_input.strip().split("\n") if k.strip()] if keywords_input else []
    if not keywords:
        # Auto-generate keywords from brand name
        keywords = [
            f"best {brand_name.lower()} alternatives",
            f"what is {brand_name.lower()}",
            f"{brand_name.lower()} review",
        ]

    competitors = []
    if competitors_input:
        for line in competitors_input.strip().split("\n"):
            if ":" in line:
                name, domain = line.split(":", 1)
                competitors.append({"name": name.strip(), "domain": domain.strip()})

    # Initialize parser
    parser = AIResponseParser(
        brand_name=brand_name,
        domain=url,
        competitors=competitors,
    )

    all_parse_results: list[ParseResult] = []
    audit_result: AuditResult | None = None

    # --- Phase 1: Site Audit ---
    with st.status("Analyzing your site...", expanded=True) as status:
        st.write("🔍 Crawling your website for AI-readiness signals...")
        audit_result = run_async(audit_site(url))

        if audit_result.reachable:
            st.write(f"✅ Site reachable (Status: {audit_result.status_code})")
        else:
            st.write("⚠️ Could not reach site — continuing with AI analysis...")

        # --- Phase 2: AI Engine Queries ---
        st.write("🤖 Querying AI search engines...")

        # Determine which engines have API keys
        from config import OPENAI_API_KEY, PERPLEXITY_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY

        available_engines = []
        if OPENAI_API_KEY:
            available_engines.append("chatgpt")
        if PERPLEXITY_API_KEY:
            available_engines.append("perplexity")
        if ANTHROPIC_API_KEY:
            available_engines.append("claude")
        if GEMINI_API_KEY:
            available_engines.append("gemini")

        if not available_engines:
            st.warning("⚠️ No AI API keys configured. Running in demo mode with simulated data.")
            # Demo mode: generate sample results
            all_parse_results = _generate_demo_results(parser, keywords)
        else:
            engine_names = ", ".join(AI_ENGINES[e]["name"] for e in available_engines)
            st.write(f"📡 Engines: {engine_names}")

            progress_bar = st.progress(0)
            total_queries = len(keywords) * len(available_engines)
            completed = 0

            for keyword in keywords:
                for template_name, template in PROMPT_TEMPLATES.items():
                    prompt = template.format(keyword=keyword)
                    st.write(f"  → Querying: *{keyword}* ({template_name})")

                    responses = run_async(query_all_engines(prompt, available_engines))

                    for resp in responses:
                        if resp.success:
                            parse_result = parser.parse(resp.engine, prompt, resp.response_text)
                            all_parse_results.append(parse_result)

                    completed += len(available_engines)
                    progress_bar.progress(min(completed / (total_queries * len(PROMPT_TEMPLATES)), 1.0))

            progress_bar.progress(1.0)

        st.write("📊 Calculating visibility score...")
        status.update(label="Analysis complete!", state="complete", expanded=False)

    # --- Phase 3: Calculate & Display Results ---
    report = calculate_visibility_report(all_parse_results)

    # Combine audit score into overall
    if audit_result and audit_result.reachable:
        # Blend: 80% AI visibility + 20% site audit
        combined_score = report.overall_score * 0.80 + audit_result.audit_score * 0.20
        report.overall_score = round(combined_score, 1)
        # Recalculate grade
        if report.overall_score >= 80:
            report.grade = "A"
        elif report.overall_score >= 60:
            report.grade = "B"
        elif report.overall_score >= 40:
            report.grade = "C"
        elif report.overall_score >= 20:
            report.grade = "D"
        else:
            report.grade = "F"

    st.divider()

    # === RESULTS DISPLAY ===

    # Overall Score
    grade_color = get_grade_color(report.grade)
    score_col1, score_col2, score_col3 = st.columns([1, 2, 1])

    with score_col2:
        st.markdown(f"""
        <div class="score-card">
            <p class="score-label">Your AI Search Visibility Score</p>
            <p class="score-big" style="color: {grade_color};">{report.overall_score}</p>
            <p style="font-size: 2rem; margin: 0; color: {grade_color};">Grade: {report.grade}</p>
            <p style="color: #94A3B8; margin-top: 1rem;">{report.summary}</p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Key Metrics
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("AI Engines Checked", f"{report.engines_total}")
    m2.metric("Engines Mentioning You", f"{report.engines_with_mention}/{report.engines_total}")
    m3.metric("Total Brand Mentions", f"{report.total_mentions}")
    m4.metric("URL Citations", f"{report.total_citations}")

    st.markdown("<br>", unsafe_allow_html=True)

    # Engine Breakdown
    st.subheader("📊 Visibility by AI Engine")
    engine_cols = st.columns(len(report.engine_scores) if report.engine_scores else 1)

    for i, es in enumerate(report.engine_scores):
        with engine_cols[i]:
            icon = AI_ENGINES.get(es.engine, {}).get("icon", "🔵")
            color = get_grade_color(
                "A" if es.score >= 80 else "B" if es.score >= 60 else "C" if es.score >= 40 else "D" if es.score >= 20 else "F"
            )

            mentioned = "✅ Mentioned" if es.brand_mentioned else "❌ Not mentioned"
            cited = "🔗 URL cited" if es.brand_url_cited else "—"
            sent_icon = "😊" if es.sentiment == "positive" else "😐" if es.sentiment == "neutral" else "😟"

            st.markdown(f"""
            <div class="engine-card">
                <h3 style="margin:0;">{icon} {es.engine_display}</h3>
                <p class="score-big" style="font-size: 2.5rem; color: {color};">{es.score}</p>
                <p style="margin: 0.25rem 0;">{mentioned}</p>
                <p style="margin: 0.25rem 0;">{cited}</p>
                <p style="margin: 0.25rem 0;">Mentions: {es.mention_count}</p>
                <p style="margin: 0.25rem 0;">Sentiment: {sent_icon} {es.sentiment}</p>
            </div>
            """, unsafe_allow_html=True)

    # Site Audit Results
    if audit_result and audit_result.reachable:
        st.markdown("<br>", unsafe_allow_html=True)
        st.subheader("🔧 Site AI-Readiness Audit")

        audit_col1, audit_col2 = st.columns(2)

        with audit_col1:
            checks = [
                ("Schema.org Structured Data", audit_result.has_schema_org, "high"),
                ("llms.txt File", audit_result.has_llms_txt, "high"),
                ("Meta Description", audit_result.has_meta_description, "medium"),
                ("Open Graph Tags", audit_result.has_og_tags, "low"),
                ("XML Sitemap", audit_result.has_sitemap, "medium"),
                ("Author Information (E-E-A-T)", audit_result.has_author, "low"),
                ("AI Bots Allowed", audit_result.ai_bots_allowed, "critical"),
            ]

            for name, passed, severity in checks:
                icon = "✅" if passed else "❌"
                st.markdown(f"{icon} **{name}**")

        with audit_col2:
            st.metric("Audit Score", f"{audit_result.audit_score}/100")
            if audit_result.schema_types:
                st.write(f"**Schema types found:** {', '.join(audit_result.schema_types)}")
            st.write(f"**Word count:** {audit_result.word_count:,}")
            if audit_result.title:
                st.write(f"**Title:** {audit_result.title}")

    # Competitor Comparison
    if report.top_competitors:
        st.markdown("<br>", unsafe_allow_html=True)
        st.subheader("🏆 Competitor Visibility")

        for comp in report.top_competitors:
            st.markdown(f"**{comp['name']}** — {comp['mentions']} mentions across AI engines")

        # Compare with own
        if report.total_mentions > 0:
            st.info(f"Your brand: {report.total_mentions} mentions vs top competitor: {report.top_competitors[0]['mentions']} mentions")

    # Recommendations
    if report.recommendations:
        st.markdown("<br>", unsafe_allow_html=True)
        st.subheader("🎯 Recommendations to Improve Your Score")

        for rec in report.recommendations:
            priority = rec["priority"].upper()
            icon = {"CRITICAL": "🔴", "HIGH": "🟠", "MEDIUM": "🟡", "LOW": "⚪"}.get(priority, "⚪")
            with st.expander(f"{icon} [{priority}] {rec['title']}", expanded=rec["priority"] in ("critical", "high")):
                st.write(rec["description"])
                st.success(f"**Action:** {rec['action']}")

    # --- CTA: Email Collection ---
    st.markdown("<br><br>", unsafe_allow_html=True)
    st.markdown("""
    <div class="cta-box">
        <h2 style="color: white; margin: 0;">Want Weekly AI Visibility Reports?</h2>
        <p style="color: #E2E8F0;">Get automated weekly monitoring, competitor tracking, and personalized recommendations.</p>
    </div>
    """, unsafe_allow_html=True)

    cta_col1, cta_col2, cta_col3 = st.columns([1, 2, 1])
    with cta_col2:
        email = st.text_input("Enter your email for early access", placeholder="you@company.com", key="email_cta")
        if st.button("🚀 Get Early Access", type="primary", use_container_width=True, key="cta_btn"):
            if email and "@" in email:
                # TODO: Save to database/Supabase
                st.balloons()
                st.success(f"🎉 You're on the list! We'll notify {email} when we launch.")
            else:
                st.error("Please enter a valid email address.")


# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------
st.markdown("<br><br>", unsafe_allow_html=True)
st.markdown(
    '<p style="text-align: center; color: #64748B; font-size: 0.85rem;">'
    'AISearchScore — Free AI Search Visibility Analyzer<br>'
    'Made with ❤️ for brands that want to be visible in the age of AI search'
    '</p>',
    unsafe_allow_html=True,
)
