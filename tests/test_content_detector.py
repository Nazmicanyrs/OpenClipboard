"""Unit tests for offline content classification."""

from openclipboard.constants import Category, ContentType
from openclipboard.core.content_detector import ContentDetector


def test_detect_url():
    url = "https://github.com/openclipboard/openclipboard"
    res = ContentDetector.detect_text_content(url)
    assert res.content_type == ContentType.URL
    assert res.category_name == Category.URLS.value


def test_detect_email():
    email = "developer@openclipboard.org"
    res = ContentDetector.detect_text_content(email)
    assert res.category_name == Category.EMAILS.value


def test_detect_phone_number():
    phone = "+1 (555) 234-5678"
    res = ContentDetector.detect_text_content(phone)
    assert res.category_name == Category.PHONE_NUMBERS.value


def test_detect_command():
    cmd = "git clone https://github.com/example/repo.git"
    res = ContentDetector.detect_text_content(cmd)
    assert res.content_type == ContentType.COMMAND
    assert res.category_name == Category.COMMANDS.value

    pip_cmd = "pip install pyside6 pytest"
    res2 = ContentDetector.detect_text_content(pip_cmd)
    assert res2.content_type == ContentType.COMMAND


def test_detect_python_code():
    code = """
def calculate_hash(content: str) -> str:
    import hashlib
    return hashlib.sha256(content.encode()).hexdigest()
"""
    res = ContentDetector.detect_text_content(code)
    assert res.content_type == ContentType.CODE
    assert res.category_name == Category.CODE.value
    assert res.metadata.get("language") == "Python"


def test_detect_sql_code():
    sql = "SELECT id, name, created_at FROM clipboard_items WHERE is_favorite = 1 ORDER BY created_at DESC;"
    res = ContentDetector.detect_text_content(sql)
    assert res.content_type == ContentType.CODE
    assert res.category_name == Category.CODE.value
    assert res.metadata.get("language") == "SQL"
