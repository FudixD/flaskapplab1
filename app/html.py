import html
import re

import nh3
from markupsafe import Markup

ALLOWED_TAGS = {
    "p", "br", "strong", "b", "em", "i", "u", "s", "h2", "h3",
    "ul", "ol", "li", "blockquote", "pre", "code", "a",
}
ALLOWED_ATTRIBUTES = {"a": {"href", "title"}}
URL_SCHEMES = {"http", "https", "mailto"}
BLOCK_END = re.compile(r"</(?:p|li|h2|h3|blockquote|pre)>|<br\s*/?>", re.IGNORECASE)


def sanitize(value):
    value = (value or "").replace("&nbsp;", " ")
    return nh3.clean(value, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES, url_schemes=URL_SCHEMES).strip()


def to_text(value):
    spaced = BLOCK_END.sub(lambda match: match.group(0) + " ", sanitize(value))
    text = html.unescape(nh3.clean(spaced, tags=set()))
    return " ".join(text.split())


def rich(value):
    return Markup(sanitize(value))
