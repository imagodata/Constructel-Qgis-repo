"""Styles QML OSIRIS embarques (secours quand public.layer_styles n'a rien).

Copie conforme des styles/osiris_*.qml de Farois main (maquette validee par
Simon le 01/12/2026, Farois PR #1556, puis Farois 640-641, Bridge 2.5.10). Lecture statique, sans QGIS ni base. Ces
garde-fous figent :
  - la palette OSIRIS : rouge #d62839 (gel), turquoise #00897b (chantiers,
    phases), gris #8a8a8a (couches secondaires), aucune hachure ;
  - les zones gelees ne lisent que start_date / end_date : « statut_gel »
    n'existe que dans la vue, la table osiris.frozen_zones ne l'a pas (et la
    vue osiris.v_frozen_zones_communs du repli n'a que les colonnes de base) ;
  - zones figees en cours / a venir, une seule classe de chantiers (en cours
    ou a venir) ;
  - etiquettes seulement sur les zones gelees et les chantiers, sous 1:5 000
    (la regle « aucune etiquette » du 19/11/2026 est revisee le 01/12/2026).
"""
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

STYLES = Path(__file__).resolve().parents[1] / "constructel_bridge" / "styles"
OSIRIS_QML = sorted(STYLES.glob("osiris_*.qml"))

RED, TEAL, GREY = "214,40,57", "0,137,123", "138,138,138"
LABELLED = {"osiris_frozen_zones", "osiris_worksites"}
LAYER_RGB = {
    "osiris_frozen_zones": RED,
    "osiris_worksites": TEAL,
    "osiris_phases_in_progress": TEAL,
    "osiris_chantiers_autorises": GREY,
    "osiris_chantiers_proches": GREY,
    "osiris_conflits": GREY,
    "osiris_deviations": GREY,
    "osiris_events": GREY,
    "osiris_hypercoordination": GREY,
}


def _opts(layer):
    return {o.get("name"): o.get("value") for o in layer.iter("Option") if o.get("name")}


def test_osiris_style_files_present():
    assert len(OSIRIS_QML) == 9
    assert {p.stem for p in OSIRIS_QML} == set(LAYER_RGB)


@pytest.mark.parametrize("qml", OSIRIS_QML, ids=lambda p: p.name)
def test_osiris_style_palette_without_hatching(qml):
    root = ET.parse(qml).getroot()
    layers = list(root.find("renderer-v2").iter("layer"))
    assert layers and "LinePatternFill" not in {la.get("class") for la in layers}
    colours = [v for la in layers for k, v in _opts(la).items()
               if k in ("color", "outline_color", "line_color")]
    colours += [ts.get("textColor") for ts in root.iter("text-style")]
    assert {",".join(c.split(",")[:3]) for c in colours} == {LAYER_RGB[qml.stem]}


@pytest.mark.parametrize("qml", OSIRIS_QML, ids=lambda p: p.name)
def test_osiris_labels_only_frozen_zones_and_worksites_below_5000(qml):
    root = ET.parse(qml).getroot()
    labeling = root.find("labeling")
    if qml.stem not in LABELLED:
        assert root.get("labelsEnabled") == "0"
        assert labeling is None
        return
    assert root.get("labelsEnabled") == "1"
    rules = list(labeling.iter("rule"))
    assert rules and all(r.get("scalemaxdenom") == "5000" for r in rules)


def test_frozen_zones_style_reads_only_dates():
    root = ET.parse(STYLES / "osiris_frozen_zones.qml").getroot()
    filters = [r.get("filter") for r in root.iter("rule") if r.get("filter")]
    assert filters and all("start_date" in f or "end_date" in f for f in filters)
    assert not any("statut_gel" in f or "jours_restants" in f for f in filters)


def test_frozen_zones_style_classes():
    root = ET.parse(STYLES / "osiris_frozen_zones.qml").getroot()
    rules = root.find("renderer-v2/rules").findall("rule")
    assert [r.get("label") for r in rules] == ["Zones figées en cours", "Zones figées à venir"]
    symbols = {s.get("name"): s for s in root.find("renderer-v2/symbols")}
    en_cours = _opts(symbols[rules[0].get("symbol")].find("layer"))
    a_venir = _opts(symbols[rules[1].get("symbol")].find("layer"))
    assert en_cours["color"] == f"{RED},38" and en_cours["outline_style"] == "solid"
    assert a_venir["style"] == "no" and a_venir["outline_style"] == "dash"


def test_worksites_style_current_or_upcoming_single_rule():
    """Farois 640 : une seule classe, chantiers en cours ou a venir."""
    root = ET.parse(STYLES / "osiris_worksites.qml").getroot()
    rules = list(root.find("renderer-v2/rules").iter("rule"))
    assert [r.get("label") for r in rules] == ["Chantiers en cours ou à venir"]
    assert "auto_end_date" in rules[0].get("filter") and "pgm_end_date" in rules[0].get("filter")
    assert not any(k in rules[0].get("filter") for k in ("procedure", "urgence"))
    symbols = {s.get("name") for s in root.find("renderer-v2/symbols")}
    assert rules[0].get("symbol") in symbols


def test_phases_style_only_in_execution():
    root = ET.parse(STYLES / "osiris_phases_in_progress.qml").getroot()
    rules = list(root.find("renderer-v2/rules").iter("rule"))
    assert [r.get("filter") for r in rules] == ["\"status_fr\" = 'En exécution'"]
