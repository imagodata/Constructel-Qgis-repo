#!/usr/bin/env python3
"""Recette native du profil Bridge, sans connexion ni dépendance à Farois.

QT_QPA_PLATFORM=offscreen python3 scripts/qgis_performance_smoke.py
Lancer dans un profil QGIS jetable (les préférences testées sont restaurées).
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from qgis.core import Qgis, QgsApplication, QgsFeature, QgsGeometry, QgsProject, QgsSettings, QgsVectorLayer
from qgis.gui import QgsAttributeTableFilterModel, QgsDualView, QgsMapCanvas
from qgis.PyQt.QtWidgets import QLabel
from qgis.testing import start_app

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin-repo/packages"))
from constructel_bridge.bridge_hardware import Hardware
from constructel_bridge.bridge_performance import (
    SETTINGS_STATE,
    TABLE_CACHE,
    TABLE_MODE,
    restore_profile,
)
from constructel_bridge.bridge_performance_dialog import PerformanceDialog
from constructel_bridge.i18n import set_language

parser = argparse.ArgumentParser()
parser.add_argument("--preview-path", type=Path)
parser.add_argument("--example-hardware", action="store_true")
args = parser.parse_args()
app = start_app()
project = QgsProject.instance()
settings = QgsSettings()
canvas = QgsMapCanvas()


class OperatorLayer(QgsVectorLayer):
    def __init__(self):
        super().__init__("Point?crs=epsg:31370&field=code:string", "subducts", "memory")

    def providerType(self):
        return "postgres"

    def source(self):
        return 'dbname=test table="wyre"."subducts" (geom) key=id'


class Iface:
    def mapCanvas(self):
        return canvas


layer = OperatorLayer()
project.addMapLayer(layer)
feature = QgsFeature(layer.fields())
feature.setAttributes(["exact"])
feature.setGeometry(QgsGeometry.fromWkt("Point(150000.123456 170000.654321)"))
layer.dataProvider().addFeatures([feature])
geometry = bytes(next(layer.getFeatures()).geometry().asWkb())
source = QgsVectorLayer.source(layer)
before = {key: settings.value(key) for key in settings.allKeys()}
threads = QgsApplication.maxThreads()

try:
    settings.setValue(TABLE_CACHE, 0)  # « All » n'est jamais choisi pour réduire la RAM.
    before_profile = {key: settings.value(key) for key in settings.allKeys()}
    set_language("fr")
    # Ouvrir ou fermer le dialogue ne doit modifier aucune préférence.
    dialog = PerformanceDialog(Iface(), operator_schemas=("wyre",))
    if args.example_hardware:
        dialog.hardware = Hardware(8*1024**3, 4, "example")
        dialog.layout().insertWidget(0, QLabel("EXEMPLE DE DÉMONSTRATION : 8 Go / 4 CPU"))
        dialog._refresh()
    assert not settings.value(SETTINGS_STATE, "")
    assert dialog.restore_button.isEnabled() is False
    assert dialog.windowTitle() == "Profil de performance"
    dialog.show()
    app.processEvents()
    assert dialog.height() <= 720, (dialog.size(), dialog.minimumSizeHint())
    assert dialog.choice.currentData() == "recommended"
    detected = dialog.hardware
    dialog.hardware = Hardware(None, None, "unknown")
    dialog._refresh()
    assert "Détection mémoire incomplète" in dialog.hardware_label.text()
    dialog.hardware = detected
    dialog._refresh()
    if args.preview_path:
        dialog.setWindowTitle("EXEMPLE : 8 Go / 4 CPU — Profil de performance")
        assert dialog.grab().save(str(args.preview_path))
    dialog.choice.setCurrentIndex(dialog.choice.findData("light"))
    dialog.apply_button.click()
    app.processEvents()
    assert settings.enumValue(TABLE_MODE, QgsAttributeTableFilterModel.ShowAll) == QgsAttributeTableFilterModel.ShowVisible
    assert settings.value(TABLE_CACHE, type=int) == 1000
    assert QgsApplication.maxThreads() == 2
    assert not project.layerTreeRoot().findLayer(layer.id()).itemVisibilityChecked()
    assert layer.isInScaleRange(1000) and not layer.isInScaleRange(10000)
    assert bytes(next(layer.getFeatures()).geometry().asWkb()) == geometry
    assert QgsVectorLayer.source(layer) == source
    # Vérifier le véritable consommateur QGIS du cache, pas seulement la clé.
    dual = QgsDualView()
    dual.init(layer, canvas)
    assert dual.masterModel().layerCache().cacheSize() == 1000
    dual.close()
    dual.deleteLater()
    snapshot = settings.value(SETTINGS_STATE)
    dialog.apply_button.click()
    assert settings.value(SETTINGS_STATE) == snapshot
    # Les transitions reprennent la baseline INITIAL, pas les bornes du palier léger.
    dialog.choice.setCurrentIndex(dialog.choice.findData("balanced"))
    dialog.apply_button.click()
    assert layer.minimumScale() == 5000 and settings.value(TABLE_CACHE, type=int) == 5000
    dialog.choice.setCurrentIndex(dialog.choice.findData("comfort"))
    dialog.apply_button.click()
    assert not layer.hasScaleBasedVisibility()
    assert project.layerTreeRoot().findLayer(layer.id()).itemVisibilityChecked()
    dialog.choice.setCurrentIndex(dialog.choice.findData("light"))
    dialog.apply_button.click()
    assert layer.minimumScale() == 2500
    assert settings.value(SETTINGS_STATE) == snapshot
    with tempfile.TemporaryDirectory() as directory:
        path = str(Path(directory) / "profile.qgs")
        assert project.write(path)
        reread = QgsProject()
        assert reread.read(path)
        assert restore_profile(reread, settings, QgsApplication)["layers"] == 1
        assert not reread.mapLayersByName("subducts")[0].hasScaleBasedVisibility()
        reread.clear()
    # L'autre copie (projet courant) possède son propre instantané d'affichage.
    dialog.restore_button.click()
    assert project.layerTreeRoot().findLayer(layer.id()).itemVisibilityChecked()
    assert not layer.hasScaleBasedVisibility()
    layer.startEditing()
    untouched = {key: settings.value(key) for key in settings.allKeys()}
    dialog.apply_button.click()
    assert "Terminez ou annulez" in dialog.message.text()
    assert {key: settings.value(key) for key in settings.allKeys()} == untouched
    layer.rollBack()
    # Confort laisse les nouvelles couches sans instantané intactes.
    dialog.choice.setCurrentIndex(dialog.choice.findData("comfort"))
    checked = project.layerTreeRoot().findLayer(layer.id()).itemVisibilityChecked()
    minimum = layer.minimumScale()
    dialog.apply_button.click()
    assert project.layerTreeRoot().findLayer(layer.id()).itemVisibilityChecked() == checked
    assert layer.minimumScale() == minimum
    dialog.restore_button.click()
    dialog.close()
    dialog.deleteLater()
    print(json.dumps({"qgis": Qgis.QGIS_VERSION,
                      "checks": "UI apply/restore, native enum+cache, repeat, edit refusal, exact geometry/source, saved project"}))
finally:
    settings.clear()
    for key, value in before.items():
        settings.setValue(key, value)
    settings.sync()
    QgsApplication.setMaxThreads(threads)
    project.clear()
    canvas.close()
