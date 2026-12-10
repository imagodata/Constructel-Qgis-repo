"""Gestion du profil de performance local depuis le menu et l'accueil Bridge."""
from __future__ import annotations

from qgis.core import QgsApplication, QgsProject, QgsSettings
from qgis.PyQt.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from .bridge_hardware import detect_hardware, profile_targets, recommended_profile
from .bridge_performance import (
    apply_profile,
    current_values,
    has_settings_profile,
    project_profile_count,
    restore_profile,
)
from .bridge_performance_layers import EditingLayerError
from .i18n import tr


class PerformanceDialog(QDialog):
    def __init__(self, iface, *, operator_schemas, parent=None):
        super().__init__(parent)
        self._iface = iface
        self._schemas = operator_schemas
        self.hardware = detect_hardware()
        self.setWindowTitle(tr("perf.title"))
        self.resize(680, 640)
        layout = QVBoxLayout(self)
        description = QLabel(tr("perf.description"), self)
        description.setWordWrap(True)
        layout.addWidget(description)
        self.hardware_label = QLabel(self)
        self.hardware_label.setWordWrap(True)
        layout.addWidget(self.hardware_label)
        layout.addWidget(QLabel(tr("perf.choice"), self))
        self.choice = QComboBox(self)
        self.choice.addItem(tr("perf.recommended"), "recommended")
        self.choice.addItem(tr("perf.light"), "light")
        self.choice.addItem(tr("perf.balanced"), "balanced")
        self.choice.addItem(tr("perf.comfort"), "comfort")
        layout.addWidget(self.choice)
        for text in (tr("perf.settings_detail"), tr("perf.project_detail"), tr("perf.scope")):
            label = QLabel(text, self)
            label.setWordWrap(True)
            layout.addWidget(label)
        self.status = QLabel(self)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.message = QLabel(self)
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        buttons = QHBoxLayout()
        self.apply_button = QPushButton(tr("perf.apply"), self)
        self.apply_button.clicked.connect(self._apply)
        buttons.addWidget(self.apply_button)
        self.restore_button = QPushButton(tr("perf.restore"), self)
        self.restore_button.clicked.connect(self._restore)
        buttons.addWidget(self.restore_button)
        layout.addLayout(buttons)
        close = QPushButton(tr("perf.close"), self)
        close.clicked.connect(self.accept)
        layout.addWidget(close)
        self.choice.currentIndexChanged.connect(lambda _index: self._refresh())
        self._refresh()

    @staticmethod
    def _profile_name(profile):
        return {"light": tr("perf.light"), "balanced": tr("perf.balanced"),
                "comfort": tr("perf.comfort")}[profile]

    def _selected_profile(self):
        selected = self.choice.currentData()
        return recommended_profile(self.hardware) if selected == "recommended" else selected

    def _refresh(self):
        settings = QgsSettings()
        values = current_values(settings, QgsApplication)
        if values["table_mode"] in ("ShowVisible", "2"):
            mode = tr("perf.visible")
        elif values["table_mode"] in ("ShowSelected", "1"):
            mode = tr("perf.selected")
        else:
            mode = tr("perf.all")
        local = tr("perf.active") if has_settings_profile(settings) else tr("perf.previous")
        layers = project_profile_count(QgsProject.instance())
        recommended = recommended_profile(self.hardware)
        selected = self._selected_profile()
        cache, threads = profile_targets(selected, self.hardware)
        ram = (f"{self.hardware.ram_bytes / 1024**3:.1f} GiB"
               if self.hardware.ram_bytes is not None else tr("perf.unknown"))
        self.hardware_label.setText(tr("perf.hardware", ram=ram,
                                       cpus=self.hardware.cpu_count or tr("perf.unknown"),
                                       recommended=self._profile_name(recommended),
                                       selected=self._profile_name(selected), cache=cache, threads=threads))
        if self.hardware.ram_bytes is None:
            self.hardware_label.setText(self.hardware_label.text() + "\n" + tr("perf.incomplete"))
        self.apply_button.setText(tr("perf.apply") if self.choice.currentData() == "recommended"
                                  else tr("perf.apply_manual"))
        self.status.setText(tr("perf.status", profile=local, layers=layers, mode=mode,
                               cache=values["cache_rows"] or tr("perf.all"),
                               threads=values["threads"] if values["threads"] > 0 else tr("perf.automatic")))
        self.restore_button.setEnabled(has_settings_profile(settings) or bool(layers))

    def _apply(self):
        self._perform(True)

    def _restore(self):
        self._perform(False)

    def _perform(self, applying):
        canvas = self._iface.mapCanvas()
        was_frozen = canvas.isFrozen()
        canvas.freeze(True)
        try:
            if applying:
                report = apply_profile(QgsProject.instance(), QgsSettings(), QgsApplication,
                                       operator_schemas=self._schemas, profile=self._selected_profile(),
                                       hardware=self.hardware)
                text = tr("perf.applied", layers=report["layers"])
            else:
                report = restore_profile(QgsProject.instance(), QgsSettings(), QgsApplication)
                text = tr("perf.restored", layers=report["layers"])
            self.message.setText(text)
        except EditingLayerError as exc:
            self.message.setText(tr("perf.editing", layer=exc.layer_name))
        except Exception as exc:  # noqa: BLE001 -- dialogue manuel : erreur lisible, pas de crash Qt
            self.message.setText(tr("perf.error", error=str(exc)))
        finally:
            canvas.freeze(was_frozen)
            if not was_frozen:
                canvas.refresh()
            self._refresh()
