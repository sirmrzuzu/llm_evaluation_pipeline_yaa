"""Markdown -> HTML, modeled on the rendering in the OpenAI interface.

Installation:  pip install markdown-it-py pygments

Why markdown-it-py instead of Python-Markdown:
  - CommonMark-compliant, and therefore close to what chat interfaces display
  - Tables and strikethrough (GitHub style) can be enabled
  - with html=False, raw HTML in the text is NOT executed but output as
    visible text. This makes the result safe enough for output with |safe
    without an additional sanitizer (bleach/nh3)
  - Links with dangerous schemes (e.g. javascript:) are rejected by the library
"""
import re
import html
from markdown_it import MarkdownIt
from pygments import highlight as _pygments_highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

# Single line breaks within a paragraph: False = like standard Markdown
# (the break becomes a space). Set to True if the responses in the
# OpenAI interface visibly break at these points.
BREAKS = False

_FORMATTER = HtmlFormatter(nowrap=True)
# $$...$$, \[...\] and \(...\), also across multiple lines
MATH_RE = re.compile(r"\$\$.+?\$\$|\\\[.+?\\\]|\\\(.+?\\\)", re.DOTALL)
PLACEHOLDER_RE = re.compile(r"MATHPLACEHOLDER(\d+)END")


def _highlight_code(code, lang, attrs):
    """Applies syntax highlighting to a code block. An empty return value means normal, escaped output."""
    if not lang:
        return ""
    try:
        lexer = get_lexer_by_name(lang)
    except ClassNotFound:
        return ""
    return _pygments_highlight(code, lexer, _FORMATTER)


_MD = MarkdownIt(
    "commonmark",
    {"html": False, "breaks": BREAKS, "highlight": _highlight_code},
).enable(["table", "strikethrough"])


def render_markdown(text):
    """Returns HTML. Empty or missing text results in an empty string."""
    if not text:
        return ""
    return _MD.render(text)

def render_markdown_with_math(text):
    stash = []

    def keep(match):
        stash.append(match.group(0))
        return f"MATHPLACEHOLDER{len(stash) - 1}END"

    protected = MATH_RE.sub(keep, text)
    rendered = render_markdown(protected)

    def restore(match):
        return html.escape(stash[int(match.group(1))])

    return PLACEHOLDER_RE.sub(restore, rendered)


# CSS for the code colors (light and dark). Computed once and included in
# base.html, see context_processor in the Flask app.
_LIGHT = HtmlFormatter(style="default").get_style_defs("pre code")
_DARK = HtmlFormatter(style="monokai").get_style_defs("pre code")
CODE_CSS = (
    _LIGHT
    + "\n@media (prefers-color-scheme: dark) {\n"
    + _DARK
    + "\n}\n"
)