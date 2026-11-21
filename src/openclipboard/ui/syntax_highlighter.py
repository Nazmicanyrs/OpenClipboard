"""Multi-language syntax highlighter using PySide6 QSyntaxHighlighter."""

import re
from typing import List, Tuple
from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat


class CodeSyntaxHighlighter(QSyntaxHighlighter):
    """Provides syntax highlighting for multiple programming languages."""

    def __init__(self, parent=None, language: str = "Python"):
        super().__init__(parent)
        self.language = language
        self.highlighting_rules: List[Tuple[re.Pattern, QTextCharFormat]] = []
        self._setup_rules()

    def set_language(self, language: str) -> None:
        self.language = language
        self._setup_rules()
        self.rehighlight()

    def _setup_rules(self) -> None:
        self.highlighting_rules.clear()

        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor("#C084FC"))
        keyword_format.setFontWeight(QFont.Bold)

        string_format = QTextCharFormat()
        string_format.setForeground(QColor("#34D399"))

        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor("#64748B"))
        comment_format.setFontItalic(True)

        function_format = QTextCharFormat()
        function_format.setForeground(QColor("#60A5FA"))

        number_format = QTextCharFormat()
        number_format.setForeground(QColor("#FBBF24"))

        keywords = {
            "Python": [
                r"\bdef\b", r"\bclass\b", r"\bimport\b", r"\bfrom\b", r"\breturn\b",
                r"\bif\b", r"\belif\b", r"\belse\b", r"\bfor\b", r"\bwhile\b", r"\btry\b",
                r"\bexcept\b", r"\bfinally\b", r"\bwith\b", r"\bas\b", r"\bpass\b",
                r"\byield\b", r"\blambda\b", r"\bTrue\b", r"\bFalse\b", r"\bNone\b",
            ],
            "JavaScript": [
                r"\bconst\b", r"\blet\b", r"\bvar\b", r"\bfunction\b", r"\breturn\b",
                r"\bif\b", r"\belse\b", r"\bfor\b", r"\bwhile\b", r"\bswitch\b",
                r"\bcase\b", r"\bbreak\b", r"\bimport\b", r"\bexport\b", r"\bdefault\b",
                r"\basync\b", r"\bawait\b", r"\bclass\b", r"\btrue\b", r"\bfalse\b", r"\bnull\b",
            ],
            "SQL": [
                r"\bSELECT\b", r"\bFROM\b", r"\bWHERE\b", r"\bINSERT\b", r"\bINTO\b",
                r"\bUPDATE\b", r"\bSET\b", r"\bDELETE\b", r"\bJOIN\b", r"\bLEFT\b",
                r"\bRIGHT\b", r"\bINNER\b", r"\bORDER\b", r"\bBY\b", r"\bGROUP\b",
                r"\bLIMIT\b", r"\bCREATE\b", r"\bTABLE\b", r"\bINDEX\b", r"\bDROP\b",
            ],
        }

        lang_keywords = keywords.get(self.language, keywords["Python"])
        for kw in lang_keywords:
            self.highlighting_rules.append((re.compile(kw, re.IGNORECASE if self.language == "SQL" else 0), keyword_format))

        self.highlighting_rules.append((re.compile(r'"[^"\\]*(\\.[^"\\]*)*"'), string_format))
        self.highlighting_rules.append((re.compile(r"'[^'\\]*(\\.[^'\\]*)*'"), string_format))
        self.highlighting_rules.append((re.compile(r"\b[0-9]+(?:\.[0-9]+)?\b"), number_format))

        comment_pattern = r"--[^\n]*" if self.language == "SQL" else r"#[^\n]*"
        self.highlighting_rules.append((re.compile(comment_pattern), comment_format))
        self.highlighting_rules.append((re.compile(r"//[^\n]*"), comment_format))
        self.highlighting_rules.append((re.compile(r"\b[A-Za-z0-9_]+(?=\()"), function_format))

    def highlightBlock(self, text: str) -> None:
        for pattern, fmt in self.highlighting_rules:
            for match in pattern.finditer(text):
                start = match.start()
                length = match.end() - start
                self.setFormat(start, length, fmt)
