import json
import logging
import re

import litellm

from s19s.config import RuntimeSettings, get_settings
from s19s.models import MetaTheme, ThemeSummary

logger = logging.getLogger(__name__)

TIER1_PROMPT = """You are helping someone with ADHD who has fast, overlapping thoughts identify the deeper psychological and cognitive themes running through their raw thoughts — not surface topics or hobbies. Given the following single thought, identify 1–2 short thematic labels (3–6 words each) that capture the underlying emotional, cognitive, or psychological pattern it reflects (e.g. "fear of losing control," "perfectionism under deadline pressure," "seeking external validation") rather than its surface subject matter (avoid labels like "work," "electronics," "3D printing"). Return JSON: {{"themes": ["...", "..."]}}

Thought: "{text}" """

TIER1_WITH_VOCAB_PROMPT = """You are helping someone with ADHD who has fast, overlapping thoughts identify the deeper psychological and cognitive themes running through their raw thoughts — not surface topics or hobbies. Given the following single thought, identify 1–2 short thematic labels (3–6 words each) that capture the underlying emotional, cognitive, or psychological pattern it reflects.

IMPORTANT: Reuse a label from the existing vocabulary below when it genuinely fits. Only invent a new label if none of the existing ones apply. This builds pattern recognition across thoughts, not one-off labels.

Existing theme vocabulary: {existing_themes}

Return JSON: {{"themes": ["...", "..."]}}

Thought: "{text}" """

META_ANALYSIS_PROMPT = """You are synthesizing recurring psychological and cognitive patterns across many thoughts from one person. Below are thematic labels extracted from individual thoughts, with how often each label appeared. Your job is to find the deeper commonalities BETWEEN these labels — meta-patterns that group similar underlying dynamics.

Identify 3–6 meta-patterns. Each meta-pattern needs:
- A short name (4–8 words) describing the umbrella dynamic
- A one-sentence description of what connects the member themes
- Which input themes belong to it (use exact strings from the list)

Every input theme must appear in exactly one meta-pattern. Return JSON:
{{"meta_themes": [{{"name": "...", "description": "...", "member_themes": ["...", "..."]}}]}}

Theme labels and counts:
{theme_lines}"""

TIER2_PROMPT = """Two thoughts from the same person were flagged as thematically similar. Thought A: "{text_a}" (themes: {themes_a}). Thought B: "{text_b}" (themes: {themes_b}). In one short phrase (5–10 words), describe the deeper psychological or cognitive thread connecting them, if one genuinely exists. If they're not meaningfully connected beyond surface wording, respond with null. Return JSON: {{"connection": "..." | null}}"""


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    return json.loads(cleaned)


async def _completion(prompt: str, runtime: RuntimeSettings) -> str:
    settings = get_settings()
    model = runtime.model if runtime.model.startswith("openai/") else f"openai/{runtime.model}"
    response = await litellm.acompletion(
        model=model,
        api_base=settings.litellm_base_url,
        api_key=settings.litellm_api_key,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    return response.choices[0].message.content or ""


async def extract_themes(
    text: str,
    runtime: RuntimeSettings,
    existing_themes: list[str] | None = None,
) -> list[str]:
    if existing_themes:
        vocab = "; ".join(existing_themes[:40])
        prompt = TIER1_WITH_VOCAB_PROMPT.format(
            existing_themes=vocab.replace('"', '\\"'),
            text=text.replace('"', '\\"'),
        )
    else:
        prompt = TIER1_PROMPT.format(text=text.replace('"', '\\"'))
    for attempt in range(2):
        try:
            content = await _completion(prompt, runtime)
            data = _extract_json(content)
            themes = data.get("themes", [])
            if isinstance(themes, list):
                return [str(t) for t in themes[:2] if t]
            return []
        except Exception:
            logger.exception("Tier 1 theme extraction failed (attempt %d)", attempt + 1)
    return []


async def meta_analyze_themes(
    theme_summary: list[ThemeSummary],
    runtime: RuntimeSettings,
) -> list[MetaTheme]:
    if len(theme_summary) < 2:
        return []

    theme_lines = "\n".join(f"- {item.theme} ({item.count}x)" for item in theme_summary)
    prompt = META_ANALYSIS_PROMPT.format(theme_lines=theme_lines.replace('"', '\\"'))
    counts = {item.theme: item.count for item in theme_summary}

    for attempt in range(2):
        try:
            content = await _completion(prompt, runtime)
            data = _extract_json(content)
            raw_meta = data.get("meta_themes", [])
            if not isinstance(raw_meta, list):
                return []

            results: list[MetaTheme] = []
            for entry in raw_meta:
                if not isinstance(entry, dict):
                    continue
                name = str(entry.get("name", "")).strip()
                description = str(entry.get("description", "")).strip()
                members = entry.get("member_themes", [])
                if not name or not isinstance(members, list):
                    continue
                member_themes = [str(m) for m in members if m]
                thought_count = sum(counts.get(theme, 0) for theme in member_themes)
                results.append(
                    MetaTheme(
                        name=name,
                        description=description,
                        member_themes=member_themes,
                        thought_count=thought_count,
                    )
                )
            return results
        except Exception:
            logger.exception("Meta-analysis failed (attempt %d)", attempt + 1)
    return []


async def label_edge(
    text_a: str,
    themes_a: list[str],
    text_b: str,
    themes_b: list[str],
    runtime: RuntimeSettings,
) -> str | None:
    prompt = TIER2_PROMPT.format(
        text_a=text_a.replace('"', '\\"'),
        themes_a=", ".join(themes_a) or "none",
        text_b=text_b.replace('"', '\\"'),
        themes_b=", ".join(themes_b) or "none",
    )
    for attempt in range(2):
        try:
            content = await _completion(prompt, runtime)
            data = _extract_json(content)
            connection = data.get("connection")
            if connection is None:
                return None
            connection_str = str(connection).strip()
            return connection_str or None
        except Exception:
            logger.exception("Tier 2 edge labeling failed (attempt %d)", attempt + 1)
    return None
