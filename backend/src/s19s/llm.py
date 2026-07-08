import json
import logging
import re

import litellm

from s19s.config import RuntimeSettings, get_settings

logger = logging.getLogger(__name__)

TIER1_PROMPT = """You are helping someone with ADHD who has fast, overlapping thoughts identify the deeper psychological and cognitive themes running through their raw thoughts — not surface topics or hobbies. Given the following single thought, identify 1–2 short thematic labels (3–6 words each) that capture the underlying emotional, cognitive, or psychological pattern it reflects (e.g. "fear of losing control," "perfectionism under deadline pressure," "seeking external validation") rather than its surface subject matter (avoid labels like "work," "electronics," "3D printing"). Return JSON: {{"themes": ["...", "..."]}}

Thought: "{text}" """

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


async def extract_themes(text: str, runtime: RuntimeSettings) -> list[str]:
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
