"""Localized dialogs for creating, editing, and filling dynamic snippet templates."""

from typing import Dict, List, Optional
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from openclipboard.core.template_engine import TemplateEngine
from openclipboard.database.models import SnippetTemplate
from openclipboard.services.i18n import tr


class TemplateEditorDialog(QDialog):
    """Create or edit a reusable dynamic snippet template."""

    def __init__(
        self,
        template: Optional[SnippetTemplate] = None,
        lang: str = "en",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.template = template
        self.lang = lang
        self.setWindowTitle(tr("edit_template" if template else "new_template_title", lang))
        self.resize(480, 380)
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        form = QFormLayout()
        self.title_input = QLineEdit(self.template.title if self.template else "")
        self.title_input.setPlaceholderText(tr("tpl_title_ph", self.lang))
        form.addRow(tr("tpl_title", self.lang), self.title_input)

        self.cat_combo = QComboBox()
        self.cat_combo.addItems(["General", "Notes", "Code", "Documents"])
        if self.template:
            idx = self.cat_combo.findText(self.template.category)
            if idx >= 0:
                self.cat_combo.setCurrentIndex(idx)
        form.addRow(tr("tpl_cat", self.lang), self.cat_combo)
        layout.addLayout(form)

        hint = QLabel(tr("tpl_hint", self.lang))
        hint.setStyleSheet("color: #6B7280; font-size: 11px;")
        layout.addWidget(hint)

        self.content_edit = QPlainTextEdit(self.template.content if self.template else "")
        self.content_edit.setPlaceholderText(tr("tpl_content_ph", self.lang))
        layout.addWidget(self.content_edit, stretch=1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        save_btn = QPushButton(tr("save", self.lang))
        save_btn.setProperty("class", "primary_btn")
        save_btn.clicked.connect(self.accept)
        btn_row.addWidget(save_btn)

        cancel_btn = QPushButton(tr("cancel", self.lang))
        cancel_btn.setProperty("class", "secondary_btn")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def get_template(self) -> Optional[SnippetTemplate]:
        title = self.title_input.text().strip()
        content = self.content_edit.toPlainText()
        if not title or not content.strip():
            return None
        if self.template:
            self.template.title = title
            self.template.content = content
            self.template.category = self.cat_combo.currentText()
            return self.template
        return SnippetTemplate(
            title=title,
            content=content,
            category=self.cat_combo.currentText(),
        )


class TemplateFillDialog(QDialog):
    """Prompt user for custom {{variable}} values and preview rendered output."""

    def __init__(
        self,
        template: SnippetTemplate,
        variables: List[str],
        clipboard_text: str = "",
        lang: str = "en",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.template = template
        self.variables = variables
        self.clipboard_text = clipboard_text
        self.lang = lang
        self._inputs: Dict[str, QLineEdit] = {}
        self.setWindowTitle(tr("tpl_fill_title", lang).format(title=template.title))
        self.resize(440, 320)
        self._init_ui()
        self._update_preview()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        form = QFormLayout()
        for var in self.variables:
            inp = QLineEdit()
            inp.setPlaceholderText(tr("tpl_enter_var", self.lang).format(var=var))
            inp.textChanged.connect(self._update_preview)
            self._inputs[var] = inp
            form.addRow(f"{var}:", inp)
        layout.addLayout(form)

        preview_lbl = QLabel(tr("tpl_preview", self.lang))
        preview_lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
        layout.addWidget(preview_lbl)

        self.preview_box = QPlainTextEdit()
        self.preview_box.setReadOnly(True)
        layout.addWidget(self.preview_box, stretch=1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        copy_btn = QPushButton(tr("tpl_copy_result", self.lang))
        copy_btn.setProperty("class", "primary_btn")
        copy_btn.clicked.connect(self.accept)
        btn_row.addWidget(copy_btn)

        cancel_btn = QPushButton(tr("cancel", self.lang))
        cancel_btn.setProperty("class", "secondary_btn")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def _update_preview(self) -> None:
        values = {k: v.text() for k, v in self._inputs.items()}
        rendered = TemplateEngine.render(self.template.content, values, self.clipboard_text)
        self.preview_box.setPlainText(rendered)

    def get_rendered_text(self) -> str:
        return self.preview_box.toPlainText()
