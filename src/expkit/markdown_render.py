"""Markdown -> HTML, angelehnt an die Darstellung in der OpenAI-Oberfläche.

Installation:  pip install markdown-it-py pygments

Warum markdown-it-py statt Python-Markdown:
  - CommonMark-konform und damit nah an dem, was Chat-Oberflächen anzeigen
  - Tabellen und Durchgestrichenes (GitHub-Stil) lassen sich einschalten
  - mit html=False wird rohes HTML im Text NICHT ausgeführt, sondern als
    sichtbarer Text ausgegeben. Dadurch ist das Ergebnis ohne zusätzlichen
    Sanitizer (bleach/nh3) sicher genug für die Ausgabe mit |safe
  - Links mit gefährlichen Schemata (z. B. javascript:) lehnt die Bibliothek ab
"""
import re
import html
from markdown_it import MarkdownIt
from pygments import highlight as _pygments_highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

# Einzelne Zeilenumbrüche innerhalb eines Absatzes: False = wie Standard-Markdown
# (Umbruch wird zum Leerzeichen). Auf True stellen, falls die Antworten in der
# OpenAI-Oberfläche an diesen Stellen sichtbar umbrechen.
BREAKS = False

_FORMATTER = HtmlFormatter(nowrap=True)
# $$...$$, \[...\] und \(...\), auch über mehrere Zeilen
MATH_RE = re.compile(r"\$\$.+?\$\$|\\\[.+?\\\]|\\\(.+?\\\)", re.DOTALL)
PLACEHOLDER_RE = re.compile(r"MATHPLACEHOLDER(\d+)END")


def _highlight_code(code, lang, attrs):
    """Färbt einen Code-Block ein. Leerer Rückgabewert = normale, escapte Ausgabe."""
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
    """Gibt HTML zurück. Leerer oder fehlender Text ergibt einen leeren String."""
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


# CSS für die Farben im Code (hell und dunkel). Wird einmal berechnet und im
# base.html eingebunden, siehe context_processor in der Flask-App.
_LIGHT = HtmlFormatter(style="default").get_style_defs("pre code")
_DARK = HtmlFormatter(style="monokai").get_style_defs("pre code")
CODE_CSS = (
    _LIGHT
    + "\n@media (prefers-color-scheme: dark) {\n"
    + _DARK
    + "\n}\n"
)
