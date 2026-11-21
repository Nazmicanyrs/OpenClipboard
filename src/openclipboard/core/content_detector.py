"""Rule-based, offline content classification and syntax detection."""

import os
import re
from typing import Dict, NamedTuple, Optional

from openclipboard.constants import Category, ContentType


class ContentClassification(NamedTuple):
    content_type: ContentType
    category_name: str
    metadata: Dict[str, str]


class ContentDetector:
    """Classifies clipboard content accurately using pattern matching and heuristics."""

    URL_PATTERN = re.compile(
        r"^(https?:\/\/|www\.)[a-zA-Z0-9\-\._~:\/\?#\[\]@!\$&'\(\)\*\+,;=%]+$",
        re.IGNORECASE,
    )
    EMAIL_PATTERN = re.compile(
        r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    )
    PHONE_PATTERN = re.compile(
        r"^(\+?\d{1,4}?[-.\s]?)?(\(?\d{2,4}\)?[-.\s]?)?[\d\s.\-]{7,15}$"
    )
    COMMAND_PREFIXES = (
        "git ", "pip ", "pip3 ", "npm ", "pnpm ", "yarn ", "docker ", "docker-compose ",
        "kubectl ", "sudo ", "chmod ", "chown ", "apt ", "apt-get ", "brew ", "cargo ",
        "python ", "python3 ", "node ", "curl ", "wget ", "ssh ", "scp ", "systemctl ",
        "cd ", "ls ", "mkdir ", "rm ", "cp ", "mv ", "cat ", "grep ", "find ", "echo "
    )

    CODE_LANG_PATTERNS = {
        "Python": re.compile(r"\b(def\s+\w+\(|import\s+\w+|from\s+\w+\s+import|class\s+\w+:|elif\s+|if\s+__name__\s*==)\b"),
        "JavaScript": re.compile(r"\b(const\s+\w+\s*=|let\s+\w+\s*=|console\.log\(|function\s*\w*\(|export\s+default|require\()\b"),
        "HTML": re.compile(r"<\s*(!DOCTYPE|html|head|body|div|span|p|a|script|style|table|form)[^>]*>", re.IGNORECASE),
        "CSS": re.compile(r"(\.[a-zA-Z0-9_-]+|#[a-zA-Z0-9_-]+|\bbody|\bhtml)\s*\{[^}]*\}"),
        "SQL": re.compile(r"\b(SELECT\s+.+\s+FROM|INSERT\s+INTO|UPDATE\s+.+\s+SET|DELETE\s+FROM|CREATE\s+TABLE|ALTER\s+TABLE)\b", re.IGNORECASE),
        "Bash": re.compile(r"^(#!\s*/bin/(bash|sh)|set\s+-[euxo]+|export\s+[A-Z_]+=)"),
        "Go": re.compile(r"\b(package\s+\w+|func\s+\w+\(|import\s+\(|fmt\.Print)"),
        "Rust": re.compile(r"\b(fn\s+\w+\(|let\s+mut\s+|impl\s+|use\s+std::|println!|match\s+)"),
        "C++": re.compile(r"\b(#include\s*<|std::cout|int\s+main\(|template\s*<class)"),
        "JSON": re.compile(r"^\s*[\{\[][\s\S]*[\}\]]\s*$"),
    }

    @classmethod
    def detect_text_content(cls, text: str) -> ContentClassification:
        stripped = text.strip()
        metadata: Dict[str, str] = {}

        if not stripped:
            return ContentClassification(ContentType.PLAIN_TEXT, Category.GENERAL.value, {})

        if cls.URL_PATTERN.match(stripped):
            return ContentClassification(ContentType.URL, Category.URLS.value, {"url": stripped})

        if cls.EMAIL_PATTERN.match(stripped):
            return ContentClassification(ContentType.PLAIN_TEXT, Category.EMAILS.value, {"email": stripped})

        if len(stripped) <= 25 and cls.PHONE_PATTERN.match(stripped):
            digit_count = sum(c.isdigit() for c in stripped)
            if 7 <= digit_count <= 15:
                return ContentClassification(ContentType.PLAIN_TEXT, Category.PHONE_NUMBERS.value, {"phone": stripped})

        single_line = "\n" not in stripped or len(stripped.splitlines()) <= 3
        if single_line:
            lower_line = stripped.lower().strip()
            if any(lower_line.startswith(prefix) for prefix in cls.COMMAND_PREFIXES):
                return ContentClassification(ContentType.COMMAND, Category.COMMANDS.value, {"command": stripped})

        if cls._is_file_path(stripped):
            return ContentClassification(ContentType.FILE_PATH, Category.DOCUMENTS.value, {"file_path": stripped})

        detected_lang = cls._detect_programming_language(text)
        if detected_lang:
            metadata["language"] = detected_lang
            metadata["lines"] = str(len(text.splitlines()))
            return ContentClassification(ContentType.CODE, Category.CODE.value, metadata)

        line_count = len(text.splitlines())
        if line_count > 6 or len(text) > 400:
            return ContentClassification(ContentType.PLAIN_TEXT, Category.NOTES.value, {"lines": str(line_count)})

        return ContentClassification(ContentType.PLAIN_TEXT, Category.GENERAL.value, {})

    @classmethod
    def _detect_programming_language(cls, text: str) -> Optional[str]:
        for lang, pattern in cls.CODE_LANG_PATTERNS.items():
            if pattern.search(text):
                if lang == "JSON":
                    import json
                    try:
                        json.loads(text)
                        return "JSON"
                    except Exception:
                        continue
                return lang
        return None

    @classmethod
    def _is_file_path(cls, text: str) -> bool:
        if "\n" in text or len(text) > 300:
            return False
        if re.match(r"^[a-zA-Z]:\\[^<>:\"/\\|?*]+", text):
            return True
        if text.startswith(("/", "~/", "./")) and not text.endswith("/"):
            ext = os.path.splitext(text)[1]
            if ext or os.path.exists(text):
                return True
        return False
