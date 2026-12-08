"""Dialogues des ressources partagées : confiance par version et détails
(Bridge 2.4.2, extraits du dock « Ressources Constructel » retiré).

Le dock faisait doublon avec la boîte à outils Processing (décision de Simon
du 07/12) : Processing est le seul endroit où trouver et lancer les
ressources. Restent ici les deux dialogues dont le contrôleur
(bridge_resources) a encore besoin :

- ``TrustDialog`` : confiance par version (spec Ressources § 8.6), ouvert par
  « Ressources à approuver… » (menu du Bridge, bouton « Examiner… » de la
  barre de messages) ;
- ``ResourceDetailsDialog`` : sa base, copie locale en LECTURE SEULE (jamais
  ouverte dans un éditeur : une copie modifiée ne vérifierait plus son
  empreinte).

Mise en forme par la feuille de style du Bridge, aucune couleur codée en dur,
taille bornée à l'écran.
"""
from __future__ import annotations

from pathlib import Path

from qgis.PyQt.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from .bridge_home_style import set_role
from .bridge_qgis_dialogs import fitted_size, style_dialog
from .i18n import tr

DETAILS_SIZE = (860, 620)
MAX_SHOWN_BYTES = 2 * 1024 * 1024
TEXT_SUFFIXES = (".py", ".model3", ".qml", ".txt", ".md", ".json", ".csv", ".svg")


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

    def __init__(self, parent, row, source: str = None, author: str = None, version_date: str = None,
                 warning: str = None):
        """2.4 : *source* (collections d'une ressource partagée, à la place du
        catalogue), *author* (auteur de la version), *version_date* et
        *warning* (dialogue de confiance) facultatifs."""
        super().__init__(parent)
        self._row = row
        style_dialog(self, tr("res.details_title", name=row.name))
        self.resize(*fitted_size(self, DETAILS_SIZE))
        layout = QVBoxLayout(self)
        self._warning = None
        if warning is not None:
            self._warning = QLabel(warning)
            self._warning.setWordWrap(True)
            set_role(self._warning, "badge")
            layout.addWidget(self._warning)

        form = QFormLayout()
        form.addRow(tr("res.details_version"), QLabel(row.detail))
        form.addRow(tr("res.details_sha"), QLabel(row.sha256))
        self._source_label = QLabel(tr("res.group_catalogue") if source is None else source)
        form.addRow(tr("res.details_source"), self._source_label)
        self._author_label = None
        if author is not None:
            self._author_label = QLabel(author)
            form.addRow(tr("res.details_author"), self._author_label)
        self._date_label = None
        if version_date is not None:
            self._date_label = QLabel(version_date or "—")
            form.addRow(tr("res.details_date"), self._date_label)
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

        self._add_buttons(layout)

        self._paths = _copy_files(row.path)
        for rel in self._paths:
            self._files.addItem(rel)
        self._files.currentRowChanged.connect(self._show)
        first = next((i for i, rel in enumerate(self._paths)
                      if rel in ("script.py", "model.model3")
                      or (rel.startswith("processing/") and rel.endswith(".py"))
                      or (rel.startswith("models/") and rel.endswith(".model3"))), 0)
        if self._paths:
            self._files.setCurrentRow(first)

    def _add_buttons(self, layout) -> None:
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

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


class TrustDialog(ResourceDetailsDialog):
    """Confiance par version (spec Ressources § 8.6) : avertissement, auteur,
    date de la version, collections, empreinte, code complet en LECTURE SEULE
    depuis la copie vérifiée (jamais importé) et liste des joints ; « Faire
    confiance à cette version » accepte, « Annuler » est le bouton par défaut."""

    def __init__(self, parent, row, author: str, version_date: str, collections):
        super().__init__(parent, row, source=", ".join(collections) or "—", author=author or "—",
                         version_date=version_date or "", warning=tr("res.trust_warning", author=author or "—"))
        self.setWindowTitle(tr("res.trust_title", name=row.name))

    def _add_buttons(self, layout) -> None:
        row = QHBoxLayout()
        row.addStretch(1)
        self._trust_button = QPushButton(tr("res.trust_accept"))
        self._trust_button.setAutoDefault(False)
        self._trust_button.clicked.connect(lambda *_args: self.accept())
        self._cancel_button = QPushButton(tr("res.trust_cancel"))
        self._cancel_button.setDefault(True)
        self._cancel_button.clicked.connect(lambda *_args: self.reject())
        row.addWidget(self._trust_button)
        row.addWidget(self._cancel_button)
        layout.addLayout(row)
