"""Text transformation helpers and color code detection."""

import base64
import json
import re
from typing import Optional
from urllib.parse import quote, unquote


HEX_COLOR_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
RGB_COLOR_RE = re.compile(
    r"^rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})(?:\s*,\s*[\d.]+)?\s*\)$",
    re.IGNORECASE,
)


def extract_color_hex(text: Optional[str]) -> Optional[str]:
    """Detect HEX or RGB(A) color strings and return normalized #RRGGBB hex."""
    if not text:
        return None
    sample = text.strip()
    if len(sample) > 40:
        return None

    m_hex = HEX_COLOR_RE.match(sample)
    if m_hex:
        val = m_hex.group(1)
        if len(val) == 3:
            val = "".join(c * 2 for c in val)
        return f"#{val.upper()}"

    m_rgb = RGB_COLOR_RE.match(sample)
    if m_rgb:
        r, g, b = int(m_rgb.group(1)), int(m_rgb.group(2)), int(m_rgb.group(3))
        if 0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255:
            return f"#{r:02X}{g:02X}{b:02X}"

    return None


class TextTransforms:
    """Pure, offline text transformation utilities."""

    @staticmethod
    def to_upper(text: str) -> str:
        return text.upper()

    @staticmethod
    def to_lower(text: str) -> str:
        return text.lower()

    @staticmethod
    def to_title(text: str) -> str:
        return text.title()

    @staticmethod
    def trim_whitespace(text: str) -> str:
        lines = [line.strip() for line in text.strip().splitlines()]
        return "\n".join(lines)

    @staticmethod
    def pretty_json(text: str) -> str:
        parsed = json.loads(text)
        return json.dumps(parsed, indent=2, ensure_ascii=False)

    @staticmethod
    def minify_json(text: str) -> str:
        parsed = json.loads(text)
        return json.dumps(parsed, separators=(",", ":"), ensure_ascii=False)

    @staticmethod
    def base64_encode(text: str) -> str:
        return base64.b64encode(text.encode("utf-8")).decode("ascii")

    @staticmethod
    def base64_decode(text: str) -> str:
        return base64.b64decode(text.strip().encode("ascii")).decode("utf-8")

    @staticmethod
    def url_encode(text: str) -> str:
        return quote(text, safe="")

    @staticmethod
    def url_decode(text: str) -> str:
        return unquote(text)
