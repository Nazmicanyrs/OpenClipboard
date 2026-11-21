"""Dynamic snippet template engine with built-in and custom placeholders."""

from datetime import datetime
import re
from typing import Dict, List, Optional
import uuid


CUSTOM_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_çğıöşüÇĞİÖŞÜ \-]+?)\s*\}\}")


class TemplateEngine:
    """Parses and renders dynamic snippet templates."""

    BUILTIN_VARS = ("{date}", "{time}", "{datetime}", "{uuid}", "{clipboard}")

    @staticmethod
    def extract_variables(template_text: str) -> List[str]:
        """Return unique custom {{variable}} names in order of appearance."""
        seen = set()
        result: List[str] = []
        for match in CUSTOM_VAR_RE.finditer(template_text or ""):
            name = match.group(1).strip()
            if name and name not in seen:
                seen.add(name)
                result.append(name)
        return result

    @staticmethod
    def render(
        template_text: str,
        variables: Optional[Dict[str, str]] = None,
        clipboard_text: str = "",
    ) -> str:
        """Substitute built-in tokens and custom {{variables}}."""
        now = datetime.now()
        rendered = template_text or ""

        rendered = rendered.replace("{date}", now.strftime("%Y-%m-%d"))
        rendered = rendered.replace("{time}", now.strftime("%H:%M"))
        rendered = rendered.replace("{datetime}", now.strftime("%Y-%m-%d %H:%M"))
        rendered = rendered.replace("{uuid}", str(uuid.uuid4()))
        rendered = rendered.replace("{clipboard}", clipboard_text or "")

        values = variables or {}

        def _replace_var(match: re.Match) -> str:
            key = match.group(1).strip()
            return values.get(key, match.group(0))

        return CUSTOM_VAR_RE.sub(_replace_var, rendered)
