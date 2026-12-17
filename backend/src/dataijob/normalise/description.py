"""Description cleaning for job pages (PLAN 3.4): sanitised HTML and plain-text snippets."""
from __future__ import annotations

import html as _html
import re

import nh3


# --- descriptions (PLAN 3.4) ---------------------------------------------------------------------------------------
# Allow-list: structure and emphasis only. No images, iframes, styles, classes or ids: the site's own typography
# renders every posting, so one company's inline styles cannot break the page (and unvibe's single image treatment holds).
ALLOWED_TAGS = {"p", "br", "ul", "ol", "li", "strong", "b", "em", "i", "h2", "h3", "h4", "a", "blockquote"}

ALLOWED_ATTRS = {"a": {"href"}}

DROP_WITH_CONTENT = {"script", "style", "iframe", "noscript", "object", "embed", "svg", "math", "template"}

SNIPPET_MAX = 300

def clean_html(raw: str | None) -> str | None:
    """Sanitised HTML for `full` content-policy jobs. Links get rel="nofollow noopener noreferrer"."""
    if not raw or not raw.strip():
        return None
    out = nh3.clean(raw, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS, clean_content_tags=DROP_WITH_CONTENT,
                    url_schemes={"http", "https", "mailto"}, link_rel="nofollow noopener noreferrer")
    out = re.sub(r"(<p>\s*(&nbsp;| )?\s*</p>\s*)+", "", out)          # empty paragraphs from Lever/Greenhouse
    return out.strip() or None

def snippet(raw: str | None, limit: int = SNIPPET_MAX) -> str | None:
    """Plain-text preview for `snippet` jobs: at most `limit` characters, cut on a word boundary, with an ellipsis."""
    if not raw:
        return None
    text = nh3.clean(raw, tags=set(), clean_content_tags=DROP_WITH_CONTENT)   # strip every tag, drop script bodies
    text = " ".join(_html.unescape(text).split())
    if not text:
        return None
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    if " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip(" ,.;:-–") + "…"

# --- role-focused excerpt (4.3c, 2026-12-17) --------------------------------------------------------------------------
# A heading that starts the role's own section. Measured on golden v2's full texts: the median ad puts it at
# character ~1,000, i.e. the first characters of an ad are mostly company boilerplate. Used by the classifier's
# excerpt and by the API's card summaries.
ROLE_HEADING = re.compile(
    r"(about (the|this) (role|position|job|opportunity|team)|the role\b|role overview|position overview|"
    r"job (description|summary|overview)|what you(\u2019|')?ll (do|be doing|work on)|what you will (do|be doing)|"
    r"your (role|mission|responsibilities|impact)\b|in this role|responsibilities|the opportunity|the position)",
    re.I)

def _cut(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    if " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip(" ,.;:-–") + "…"

def role_excerpt(raw: str | None, limit: int) -> str | None:
    """≤ limit chars of plain text, starting at the first capitalised role heading when there is one."""
    text = snippet(raw, 1_000_000) if raw else None
    if not text:
        return None
    for m in ROLE_HEADING.finditer(text):
        if text[m.start()].isupper():          # a heading ("About the role"), not prose ("sizing the opportunity")
            text = text[m.start():]
            break
    return _cut(text, limit)
