"""Dock « Ressources Constructel » et dialogue Détails (panneau Ressources, lot 2).

Vue seulement : le contrôleur (bridge_resources) calcule un ``DockView`` à
partir du modèle sans Qt (bridge_resources_model) et le passe à ``render``.
Le dock dessine les groupes dans l'ordre reçu (``GROUP_ORDER``) : les lots
suivants ajoutent leurs groupes sans toucher à cette vue.

Mise en forme par la feuille de style du Bridge (objet ``bridgeResources``,
couleurs de la palette QGIS, aucune couleur de fond codée en dur). Le dialogue
Détails montre la copie locale en LECTURE SEULE : il ne l'ouvre dans aucun
éditeur (une copie modifiée ne vérifierait plus son empreinte).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from qgis.core import QgsApplication
from qgis.PyQt.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDockWidget,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QPlainTextEdit,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .bridge_home_style import home_style_sheet, set_role
from .bridge_qgis_dialogs import fitted_size, style_dialog
from .bridge_resources_model import filter_rows
from .i18n import tr

DOCK_OBJECT_NAME = "ConstructelBridgeResourcesDock"
DETAILS_SIZE = (860, 620)
MAX_SHOWN_BYTES = 2 * 1024 * 1024
TEXT_SUFFIXES = (".py", ".model3", ".qml", ".txt", ".md", ".json", ".csv", ".svg")
_COLUMNS = 4  # nom, détail, état, actions


@dataclass(frozen=True)
class DockView:
    groups: tuple
    status_key: str
    status_params: dict
    syncing: bool
    rs_available: bool


def _theme_icon(name: str):
    try:
        icon = QgsApplication.getThemeIcon(name)
    except Exception:  # noqa: BLE001 -- hors QGIS (stubs, fumée)
        return None
    try:
        return None if icon is None or icon.isNull() else icon
    except Exception:  # noqa: BLE001
        return None


def group_title(group) -> str:
    if group.key == "catalogue":
        return tr("res.group_catalogue")
    return group.title_param


def state_label(row) -> str:
    version = row.kept_version
    if row.state == "ok":
        return tr("res.state_ok")
    if row.state == "kept_previous":
        if row.reason == "hash":
            return tr("res.state_kept_hash", version=version)
        return tr("res.state_kept_download", version=version)
    if row.reason == "hash":
        return tr("res.state_unavailable_hash")
    if row.reason == "altered":
        return tr("res.state_unavailable_altered")
    if row.reason == "load_error":
        return tr("res.state_load_error")
    if row.reason == "qgis_version":
        return tr("res.state_qgis_version", version=row.required_qgis)
    return tr("res.state_unavailable_download")


def duplicate_hint(row, rs_available: bool) -> str:
    """Explication du doublon Resource Sharing (un paragraphe par outil)."""
    hints = []
    for twin in row.duplicate_of:
        name = twin.partition(":")[2]
        if rs_available:
            hints.append(tr("res.duplicate_help_rs", name=name))
        else:
            hints.append(tr("res.duplicate_help_folder", name=name))
    return "\n\n".join(hints)


def kind_label(row) -> str:
    if row.kind == "model":
        return tr("res.kind_model")
    if row.kind == "mixed":
        return tr("res.kind_script") + " · " + tr("res.kind_model")
    return tr("res.kind_script")


def status_text(view: DockView) -> str:
    params = view.status_params
    if view.status_key == "res.status_syncing":
        return tr("res.status_syncing")
    if view.status_key == "res.status_offline":
        return tr("res.status_offline", date=params.get("date", ""))
    if view.status_key == "res.status_read":
        return tr("res.status_read", date=params.get("date", ""))
    return tr("res.status_never")


class ResourcesDock(QDockWidget):
    """Dock caché par défaut ; QGIS mémorise visibilité et position par son
    nom d'objet."""

    def __init__(self, parent, on_refresh: Callable, on_run: Callable, on_details: Callable):
        super().__init__(parent)
        self._on_run = on_run
        self._on_details = on_details
        self._view = DockView((), "res.status_never", {}, False, False)
        self.setObjectName(DOCK_OBJECT_NAME)
        self.setWindowTitle(tr("res.dock_title"))

        content = QWidget()
        content.setObjectName("bridgeResources")
        content.setMinimumWidth(260)
        layout = QVBoxLayout(content)

        header = QHBoxLayout()
        self._search = QLineEdit()
        self._search.setPlaceholderText(tr("res.search"))
        self._search.setClearButtonEnabled(True)
        self._refresh = QToolButton()
        self._refresh.setText("⟳")
        self._refresh.setToolTip(tr("res.refresh"))
        self._refresh.setAutoRaise(True)
        icon = _theme_icon("/mActionRefresh.svg")
        if icon is not None:
            self._refresh.setIcon(icon)
        self._refresh.clicked.connect(lambda *_args: on_refresh())
        header.addWidget(self._search)
        header.addWidget(self._refresh)
        layout.addLayout(header)

        self._tree = QTreeWidget()
        self._tree.setObjectName("bridgeResourcesTree")
        self._tree.setColumnCount(_COLUMNS)
        self._tree.setHeaderHidden(True)
        self._tree.setRootIsDecorated(True)
        tree_header = self._tree.header()
        tree_header.setStretchLastSection(False)
        tree_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        tree_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        tree_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        tree_header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._tree.setColumnWidth(2, 120)
        layout.addWidget(self._tree)

        self._empty = QLabel(tr("res.empty_search"))
        set_role(self._empty, "muted")
        self._empty.setWordWrap(True)
        self._empty.setVisible(False)
        layout.addWidget(self._empty)

        self._status = QLabel(tr("res.status_never"))
        set_role(self._status, "muted")
        self._status.setWordWrap(True)
        layout.addWidget(self._status)

        content.setStyleSheet(home_style_sheet(content.palette()))
        self.setWidget(content)
        self._search.textChanged.connect(lambda _text: self._fill())

    def render(self, view: DockView) -> None:
        self._view = view
        self._refresh.setEnabled(not view.syncing)
        self._status.setText(status_text(view))
        self._fill()

    def _fill(self) -> None:
        view = self._view
        self._tree.clear()
        text = self._search.text()
        groups = filter_rows(list(view.groups), text)
        for group in groups:
            top = QTreeWidgetItem(self._tree, [group_title(group)])
            top.setFirstColumnSpanned(True)
            for row in group.rows:
                self._add_row(top, row)
            top.setExpanded(True)
        self._empty.setVisible(bool(view.groups) and not groups and bool(text.strip()))

    def _add_row(self, parent, row) -> None:
        state = state_label(row)
        if row.duplicate_of:
            state = state + " · " + tr("res.duplicate")
        item = QTreeWidgetItem(parent, [row.name, row.detail, state])
        if row.duplicate_of:
            tip = duplicate_hint(row, self._view.rs_available)
            icon = _theme_icon("/mIconWarning.svg")
        else:
            tip = kind_label(row) + (" — " + row.description if row.description else "")
            icon = _theme_icon("/processingModel.svg" if row.kind == "model" else "/processingAlgorithm.svg")
        item.setToolTip(0, tip)
        item.setToolTip(2, state)
        if icon is not None:
            item.setIcon(0, icon)

        cell = QWidget()
        cell_layout = QHBoxLayout(cell)
        cell_layout.setContentsMargins(0, 0, 0, 0)
        cell_layout.setSpacing(2)

        run = QToolButton(cell)
        run.setText("▶")
        run.setToolTip(tr("res.run"))
        run.setAutoRaise(True)
        if not row.algorithm_ids:
            run.setEnabled(False)
        elif len(row.algorithm_ids) == 1:
            alg_id = row.algorithm_ids[0]
            run.clicked.connect(lambda *_args, r=row, a=alg_id: self._on_run(r, a))
        else:
            menu = QMenu(run)
            names = list(row.algorithm_names) + [""] * len(row.algorithm_ids)
            for alg_id, name in zip(row.algorithm_ids, names):
                action = menu.addAction(name or alg_id)
                action.triggered.connect(lambda *_args, r=row, a=alg_id: self._on_run(r, a))
            run.setMenu(menu)
            run.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        more = QToolButton(cell)
        more.setText("⋯")
        more.setToolTip(tr("res.more"))
        more.setAutoRaise(True)
        more_menu = QMenu(more)
        view_code = more_menu.addAction(tr("res.view_code"))
        view_code.triggered.connect(lambda *_args, r=row: self._on_details(r))
        details = more_menu.addAction(tr("res.details"))
        details.triggered.connect(lambda *_args, r=row: self._on_details(r))
        more.setMenu(more_menu)
        more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        cell_layout.addWidget(run)
        cell_layout.addWidget(more)
        self._tree.setItemWidget(item, 3, cell)


def _copy_files(root: str) -> list:
    """Fichiers de la copie locale (chemins POSIX relatifs, triés), sans
    suivre de lien symbolique ni lister les caches."""
    if not root:
        return []
    base = Path(root)
    files = []
    try:
        for path in base.rglob("*"):
            rel = path.relative_to(base)
            if "__pycache__" in rel.parts or path.is_symlink() or not path.is_file():
                continue
            files.append(rel.as_posix())
    except OSError:
        return []
    return sorted(files)


class ResourceDetailsDialog(QDialog):
    """Version, empreinte, source, copie locale, algorithmes, et fichiers de
    la copie en lecture seule (réutilisable par le dialogue de confiance du
    lot 4)."""

    def __init__(self, parent, row):
        super().__init__(parent)
        self._row = row
        style_dialog(self, tr("res.details_title", name=row.name))
        self.resize(*fitted_size(self, DETAILS_SIZE))
        layout = QVBoxLayout(self)

        form = QFormLayout()
        form.addRow(tr("res.details_version"), QLabel(row.detail))
        form.addRow(tr("res.details_sha"), QLabel(row.sha256))
        form.addRow(tr("res.details_source"), QLabel(tr("res.group_catalogue")))
        form.addRow(tr("res.details_copy"), QLabel(row.path or "—"))
        form.addRow(tr("res.details_algorithms"), QLabel(", ".join(row.algorithm_ids) or "—"))
        layout.addLayout(form)

        files_title = QLabel(tr("res.details_files"))
        set_role(files_title, "muted")
        layout.addWidget(files_title)
        body = QHBoxLayout()
        self._files = QListWidget()
        self._files.setMaximumWidth(260)
        self._code = QPlainTextEdit()
        self._code.setReadOnly(True)
        self._code.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        body.addWidget(self._files)
        body.addWidget(self._code)
        layout.addLayout(body)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._paths = _copy_files(row.path)
        for rel in self._paths:
            self._files.addItem(rel)
        self._files.currentRowChanged.connect(self._show)
        first = next((i for i, rel in enumerate(self._paths)
                      if (rel.startswith("processing/") and rel.endswith(".py"))
                      or (rel.startswith("models/") and rel.endswith(".model3"))), 0)
        if self._paths:
            self._files.setCurrentRow(first)

    def _show(self, index: int) -> None:
        if not 0 <= index < len(self._paths):
            self._code.setPlainText("")
            return
        rel = self._paths[index]
        if not rel.lower().endswith(TEXT_SUFFIXES):
            self._code.setPlainText(tr("res.details_binary"))
            return
        try:
            with open(Path(self._row.path) / rel, "rb") as handle:
                data = handle.read(MAX_SHOWN_BYTES)
        except OSError as exc:
            self._code.setPlainText(str(exc))
            return
        self._code.setPlainText(data.decode("utf-8", errors="replace"))
