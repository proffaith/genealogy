"""Extract structured family data from a Word (.docx) chapter.

Pipeline:
  read_docx(path)      -> raw text of the document
  detect_chapters(txt) -> list of {heading, start, end} offsets
  extract_family(text, api_key) -> FamilyData via Claude API

We send the full chapter text to Claude and ask for JSON that follows
the schema in schema.py. The prompt is cached so repeated calls only pay
for the chapter text + output.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import docx  # python-docx

from schema import FamilyData


# Latest cost-effective model for structured extraction.
# Sonnet 4.6 is the right tradeoff for prose like this; Haiku 4.5 is
# tempting on cost but Sonnet is noticeably more reliable on subtle
# parent/child cues in 19th-century-style prose.
MODEL = "claude-sonnet-4-6"

# Hard cap on output. A dense chapter with many descendants can produce
# 30k+ tokens of JSON (Chapter 2 of the memoir already produces ~15k).
# Sonnet 4.6 supports up to 64k output tokens natively.
MAX_TOKENS = 32000


SYSTEM_PROMPT = """You extract structured genealogy data from prose chapters of a family memoir.

OUTPUT FORMAT — return a single valid JSON object with this shape:

{
  "summary": "one-sentence description of what this chapter covers",
  "people": [
    {
      "id": "p1",
      "name": "Full Name as written",
      "maiden_name": "Surname" | null,
      "birth_year": "1850" | "about 1850" | null,
      "birth_place": "City, County, State" | null,
      "death_year": "1920" | null,
      "death_place": "City, County, State" | null,
      "notes": "one short distinguishing fact" | null
    }
  ],
  "marriages": [
    {"husband": "p1", "wife": "p2", "date": "1880" | null, "place": null}
  ],
  "parent_child": [
    {"parent": "p1", "child": "p3"}
  ]
}

EXTRACTION RULES — read carefully, the author follows consistent conventions:

1. Assign every named person a unique id (p1, p2, ...). Reuse the SAME id everywhere that person appears, even when they are mentioned in multiple paragraphs.

2. The author uses an indentation hierarchy for descendants:
     "1.", "2.", "3."           = children of the person introduced in the preceding paragraph
     "a.", "b.", "c."           = grandchildren (children of the numbered person above)
     "1)", "2)"                 = great-grandchildren
     "a)", "b)"                 = great-great-grandchildren
   When you see this hierarchy, generate parent_child links accordingly.

3. Inline parentheses like "(1884-1954)" give birth and death years for the person they follow.

4. The author writes maiden surnames in ALL CAPITAL LETTERS (e.g., "Emma L. CLARK", "married Mary RITMEIR"). Capture these as maiden_name when the woman is being married, and use the full name including the maiden surname for the wife's `name` field.

5. The chapter's NARRATIVE paragraphs (before the numbered lists) introduce a parent or couple. These usually include a sentence like "X married Y" — create a marriage record for that pair.

6. If the author writes "X remarried Z", create a SECOND marriage for X to Z. Children listed BEFORE the remarriage belong to the first wife; children listed AFTER belong to the second wife. Read carefully.

7. Skip people who appear only by role with no name ("his second son", "her husband", "an unknown Clark"). Do not invent placeholders.

8. Be conservative: if a relationship is implied but not explicitly stated, omit it.

9. Place names: keep them verbatim ("Hancock, Washington County, Md.").

10. The author often inserts genealogical metadata like "He was my great-grandfather" — that is a clue about the relationship to the author, not data about the person. Ignore it. Just extract the person.

11. Return ONLY valid JSON. No markdown code fences, no commentary, no preamble. Start your response with `{` and end with `}`."""


def read_docx(path: str | Path) -> str:
    """Read a .docx file and return its paragraphs joined by newlines."""
    doc = docx.Document(str(path))
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def detect_chapters(text: str) -> list[dict]:
    """Find chapter and major-section headings in the text.

    Returns a list of {heading, start, end} character offsets, ordered by
    appearance. If no chapters are detected, returns [{heading: 'Entire
    document', start: 0, end: len(text)}].
    """
    patterns = [
        r"^(Chapter\s+\d+[:.][^\n]+)$",
        r"^(Part\s+[IVX0-9]+[:,][^\n]+)$",
    ]
    matches: list[tuple[int, str]] = []
    for pat in patterns:
        for m in re.finditer(pat, text, re.MULTILINE):
            matches.append((m.start(), m.group(1).strip()))
    matches.sort()

    if not matches:
        return [{"heading": "Entire document", "start": 0, "end": len(text)}]

    chapters: list[dict] = []
    for i, (start, heading) in enumerate(matches):
        end = matches[i + 1][0] if i + 1 < len(matches) else len(text)
        chapters.append({"heading": heading, "start": start, "end": end})
    return chapters


def extract_chapter_text(full_text: str, chapter: dict) -> str:
    return full_text[chapter["start"]:chapter["end"]]


def extract_family(chapter_text: str, api_key: str) -> FamilyData:
    """Call Claude to convert chapter prose into a FamilyData.

    Uses prompt caching so the system instructions are billed once per
    five-minute window — repeated calls within that window only pay for
    the chapter text and output.
    """
    # Imported here so the GUI can launch without the SDK installed
    # (useful for the "test with sample JSON" path).
    from anthropic import Anthropic

    client = Anthropic(api_key=api_key)

    # Use streaming because dense chapters can exceed the 10-minute non-stream
    # timeout. We still collect the full output before parsing.
    with client.messages.stream(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        temperature=0,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[
            {
                "role": "user",
                "content": (
                    "Extract the genealogy from this chapter and return JSON only:\n\n"
                    + chapter_text
                ),
            }
        ],
    ) as stream:
        response = stream.get_final_message()

    raw = "".join(
        block.text for block in response.content if getattr(block, "text", None)
    ).strip()

    # Defensive: if the model wrapped the JSON in code fences despite
    # instructions, strip them.
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

    try:
        return FamilyData.from_json(raw)
    except json.JSONDecodeError as e:
        # The most common cause is hitting MAX_TOKENS and getting a truncated
        # response. Save the raw output so the failure is debuggable, then
        # re-raise with a friendlier message.
        debug_path = Path.home() / ".faith_chart_maker_last_raw.json"
        try:
            debug_path.write_text(raw, encoding="utf-8")
        except OSError:
            pass
        stop_reason = getattr(response, "stop_reason", None)
        hint = ""
        if stop_reason == "max_tokens":
            hint = (
                " The response was cut off because the chapter is very long. "
                "Try a shorter chapter, or ask Tim to increase the output limit."
            )
        raise RuntimeError(
            f"The model's response was not valid JSON.{hint} "
            f"(Raw response saved to {debug_path}.)"
        ) from e
