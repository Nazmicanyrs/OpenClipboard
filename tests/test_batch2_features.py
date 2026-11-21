"""Tests for Dynamic Snippet Templates, Multi-Select Merge, Drag & Drop MIME, and Mini Window."""

import io
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
import pytest

from openclipboard.config import AppSettings
from openclipboard.constants import ContentType
from openclipboard.core.cleanup_manager import CleanupManager
from openclipboard.core.clipboard_monitor import ClipboardMonitor
from openclipboard.core.template_engine import TemplateEngine
from openclipboard.database.connection import CURRENT_SCHEMA_VERSION, DatabaseManager
from openclipboard.database.models import ClipboardItem, SearchFilter, SnippetTemplate
from openclipboard.database.repository import ClipboardRepository
from openclipboard.storage.backup_manager import BackupManager
from openclipboard.storage.image_storage import ImageStorageManager
from openclipboard.ui.clipboard_card import ClipboardCardWidget
from openclipboard.ui.main_window import MainWindow
from openclipboard.ui.mini_window import MiniFloatingWindow
from openclipboard.ui.template_dialogs import TemplateEditorDialog, TemplateFillDialog


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if not app:
        app = QApplication([])
    return app


def test_template_engine_extract_and_render():
    tpl = "Hello {{name}}, date={date}, clip={clipboard}, again={{name}}, id={uuid}"
    vars_found = TemplateEngine.extract_variables(tpl)
    assert vars_found == ["name"]

    rendered = TemplateEngine.render(tpl, {"name": "Ali"}, clipboard_text="TEST_CLIP")
    assert "Hello Ali," in rendered
    assert "clip=TEST_CLIP" in rendered
    assert "again=Ali" in rendered
    assert "{date}" not in rendered
    assert "{uuid}" not in rendered


def test_template_crud_and_schema_v3():
    db = DatabaseManager(":memory:")
    assert db.get_schema_version() == CURRENT_SCHEMA_VERSION
    repo = ClipboardRepository(db)

    tpl = SnippetTemplate(title="Meeting", content="Topic: {{topic}}", category="Notes")
    repo.add_template(tpl)

    all_tpls = repo.get_templates()
    assert len(all_tpls) == 1
    assert all_tpls[0].title == "Meeting"

    tpl.title = "Weekly Meeting"
    assert repo.update_template(tpl) is True
    repo.increment_template_usage(tpl.id)
    updated = repo.get_templates("Weekly")
    assert len(updated) == 1
    assert updated[0].usage_count == 1

    assert repo.delete_template(tpl.id) is True
    assert len(repo.get_templates()) == 0


def test_drag_and_drop_mime_data(tmp_path, qapp):
    img_storage = ImageStorageManager(tmp_path / "images")

    # Text / URL MIME
    url_item = ClipboardItem(
        content_type=ContentType.URL,
        text_content="https://openclipboard.org",
        content_hash="h_url_drag",
    )
    url_card = ClipboardCardWidget(url_item, img_storage)
    url_mime = url_card.build_mime_data()
    assert url_mime.hasText()
    assert url_mime.text() == "https://openclipboard.org"
    assert url_mime.hasUrls()

    # Image MIME
    img = Image.new("RGB", (40, 40), color="purple")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    fname, _, _, _ = img_storage.save_image_bytes("img_drag_1", buf.getvalue(), "PNG")

    img_item = ClipboardItem(
        id="img_drag_1",
        content_type=ContentType.IMAGE,
        image_path=fname,
        content_hash="h_img_drag",
    )
    img_card = ClipboardCardWidget(img_item, img_storage)
    img_mime = img_card.build_mime_data()
    assert img_mime.hasImage()
    assert img_mime.hasUrls()


def test_multi_select_merge_and_mini_window(tmp_path, qapp):
    db = DatabaseManager(":memory:")
    repo = ClipboardRepository(db)
    img_storage = ImageStorageManager(tmp_path / "images")
    settings = AppSettings(data_dir=str(tmp_path))
    monitor = ClipboardMonitor(repo, img_storage, settings)
    cleanup = CleanupManager(repo, img_storage, settings)
    backup = BackupManager(repo, tmp_path / "images", tmp_path / "backups")

    i1 = repo.add_item(ClipboardItem(text_content="First line", content_hash="m1"))
    i2 = repo.add_item(ClipboardItem(text_content="Second line", content_hash="m2"))

    win = MainWindow(repo, img_storage, monitor, cleanup, backup, settings)
    win._on_card_clicked(i1, False)
    win._on_card_clicked(i2, True)
    assert len(win._multi_selected_ids) == 2
    assert not win.merge_bar.isHidden()

    merged = win.merge_selected_items(separator=" | ")
    assert merged in ("First line | Second line", "Second line | First line")
    assert win.merge_bar.isHidden()

    # Mini window check
    mini = win.mini_window
    assert isinstance(mini, MiniFloatingWindow)
    assert bool(mini.windowFlags() & Qt.WindowStaysOnTopHint)
    mini.refresh()
    assert mini.list_widget.count() == 2

    # Template dialogs smoke check
    tpl = SnippetTemplate(title="Hi", content="Hi {{user}}")
    ed = TemplateEditorDialog(tpl)
    assert ed.get_template().title == "Hi"
    fill = TemplateFillDialog(tpl, ["user"])
    fill._inputs["user"].setText("Naz")
    assert fill.get_rendered_text() == "Hi Naz"


def test_clear_history_and_delete_multi_selected(tmp_path, qapp):
    db = DatabaseManager(":memory:")
    repo = ClipboardRepository(db)
    img_storage = ImageStorageManager(tmp_path / "images")
    settings = AppSettings(data_dir=str(tmp_path))
    monitor = ClipboardMonitor(repo, img_storage, settings)
    cleanup = CleanupManager(repo, img_storage, settings)
    backup = BackupManager(repo, tmp_path / "images", tmp_path / "backups")

    a = repo.add_item(ClipboardItem(text_content="A", content_hash="ca"))
    b = repo.add_item(ClipboardItem(text_content="B", content_hash="cb"))
    fav = repo.add_item(ClipboardItem(text_content="Fav", content_hash="cfav", is_favorite=True))

    win = MainWindow(repo, img_storage, monitor, cleanup, backup, settings)
    win._on_card_clicked(a, False)
    win._on_card_clicked(b, True)
    deleted = win.delete_multi_selected_items()
    assert deleted == 2

    # Add another normal item and test clear_history keeping favorites vs deleting all
    repo.add_item(ClipboardItem(text_content="C", content_hash="cc"))
    cleared_keep = win.clear_history(keep_favorites=True)
    assert cleared_keep == 3
    remaining = repo.search_items(SearchFilter())
    assert len(remaining) == 1 and remaining[0].id == fav.id

    cleared_all = win.clear_history(keep_favorites=False)
    assert cleared_all == 1
    assert len(repo.search_items(SearchFilter())) == 0


def test_deleted_items_do_not_reseed_on_restart(tmp_path):
    """Ensure deleting all items/templates persists across app restarts."""
    db_file = tmp_path / "persistent.db"
    db1 = DatabaseManager(db_file)
    repo1 = ClipboardRepository(db1)

    # First launch seeds sample items & templates
    assert len(repo1.search_items(SearchFilter())) == 4
    assert len(repo1.get_templates()) == 3

    # User deletes everything
    repo1.clear_all(keep_favorites=False)
    for tpl in repo1.get_templates():
        repo1.delete_template(tpl.id)

    assert len(repo1.search_items(SearchFilter())) == 0
    assert len(repo1.get_templates()) == 0

    # Simulate app restart
    db2 = DatabaseManager(db_file)
    repo2 = ClipboardRepository(db2)
    assert len(repo2.search_items(SearchFilter())) == 0
    assert len(repo2.get_templates()) == 0


def test_vault_passphrase_verification_against_db():
    db = DatabaseManager(":memory:")
    repo = ClipboardRepository(db)

    # Not initialized yet
    assert repo.is_vault_initialized() is False

    # Initialize with master passphrase
    assert repo.verify_or_initialize_vault("MySecretMaster123!") is True
    assert repo.is_vault_initialized() is True

    # Verifier stored in vaults table must NOT contain plaintext passphrase
    with db.get_connection() as conn:
        row = conn.execute("SELECT verifier FROM vaults WHERE name = 'Default Vault'").fetchone()
    assert row is not None
    assert "MySecretMaster123!" not in row["verifier"]

    # Wrong passphrases must be rejected
    assert repo.verify_or_initialize_vault("wrong") is False
    assert repo.verify_or_initialize_vault("123456") is False
    assert repo.verify_or_initialize_vault("") is False

    # Correct passphrase succeeds
    assert repo.verify_or_initialize_vault("MySecretMaster123!") is True


def test_multiple_named_vaults_isolation():
    from openclipboard.security.encryption import VaultCrypto
    import hashlib

    db = DatabaseManager(":memory:")
    repo = ClipboardRepository(db)

    v_work = repo.create_vault("İş Kasası", "WorkPass_111")
    v_personal = repo.create_vault("Kişisel Kasa", "PersonalPass_222")

    vaults = repo.get_vaults()
    assert [v.name for v in vaults] == ["İş Kasası", "Kişisel Kasa"]

    # Each vault only accepts its own passphrase
    assert repo.verify_vault_passphrase(v_work.id, "WorkPass_111") is True
    assert repo.verify_vault_passphrase(v_work.id, "PersonalPass_222") is False
    assert repo.verify_vault_passphrase(v_personal.id, "PersonalPass_222") is True
    assert repo.verify_vault_passphrase(v_personal.id, "WorkPass_111") is False

    # Items are isolated per vault_id
    enc1 = VaultCrypto.encrypt("WorkSecret", "WorkPass_111")
    enc2 = VaultCrypto.encrypt("PersonalSecret", "PersonalPass_222")
    repo.add_item(
        ClipboardItem(
            content_hash=hashlib.sha256(enc1.encode()).hexdigest(),
            is_sensitive=True,
            is_encrypted=True,
            encrypted_payload=enc1,
            vault_id=v_work.id,
        )
    )
    repo.add_item(
        ClipboardItem(
            content_hash=hashlib.sha256(enc2.encode()).hexdigest(),
            is_sensitive=True,
            is_encrypted=True,
            encrypted_payload=enc2,
            vault_id=v_personal.id,
        )
    )

    work_items = repo.search_items(SearchFilter(only_vault=True, vault_id=v_work.id))
    assert len(work_items) == 1
    assert VaultCrypto.decrypt(work_items[0].encrypted_payload, "WorkPass_111") == "WorkSecret"

    # Deleting one vault leaves the other intact
    assert repo.delete_vault(v_work.id) is True
    assert len(repo.get_vaults()) == 1
    assert len(repo.search_items(SearchFilter(only_vault=True, vault_id=v_personal.id))) == 1
