"""Application constants and enumerations."""

from enum import Enum


class ContentType(str, Enum):
    PLAIN_TEXT = "text"
    RICH_TEXT = "rich_text"
    URL = "url"
    CODE = "code"
    IMAGE = "image"
    FILE_PATH = "file_path"
    FILE_LIST = "file_list"
    COMMAND = "command"


class Category(str, Enum):
    GENERAL = "General"
    CODE = "Code"
    URLS = "URLs"
    EMAILS = "Emails"
    PHONE_NUMBERS = "Phone Numbers"
    IMAGES = "Images"
    DOCUMENTS = "Documents"
    COMMANDS = "Commands"
    NOTES = "Notes"


class SensitiveType(str, Enum):
    NONE = "none"
    PASSWORD = "password"
    API_KEY = "api_key"
    ACCESS_TOKEN = "access_token"
    PRIVATE_KEY = "private_key"
    CREDIT_CARD = "credit_card"
    AUTH_HEADER = "auth_header"
    DB_CONN_STR = "db_conn_str"


class RetentionPeriod(str, Enum):
    ONE_DAY = "1_day"
    SEVEN_DAYS = "7_days"
    THIRTY_DAYS = "30_days"
    NINETY_DAYS = "90_days"
    FOREVER = "forever"


DEFAULT_EXCLUDED_APPS = [
    "1Password",
    "Bitwarden",
    "KeePass",
    "KeePassXC",
    "LastPass",
    "Enpass",
    "Dashlane",
    "NordPass",
]
