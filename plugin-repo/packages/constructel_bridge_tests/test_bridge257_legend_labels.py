"""Bridge 2.5.7 : au changement de langue FR/EN/PT, les libelles de la legende
(regles du rendu par regles, categories du rendu categorise) suivent la
langue, comme les noms de couches et de groupes.

Constat du 23/12/2026 (Bridge 2.5.5, base locale) : la legende melangeait les
langues, meme en francais (cables et fourreaux en francais, zones,
structures, sous-fourreaux et points de demande en anglais ou mixtes).

Regles : une table de traduction par couche (les dix couches d'un operateur,
osiris.frozen_zones et osiris.worksites) ; une regle est reconnue par son
libelle, jamais par son filtre ; filtres, valeurs et symboles inchanges ;
FR -> PT -> FR redonne l'etat de depart ; un libelle inconnu n'est pas
touche ; rien n'est enregistre en base (layer_styles). Doublures fakes19 et
rendus factices, aucun QGIS ni aucune base."""
from __future__ import annotations

import copy
import importlib.util
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from constructel_bridge import bridge_operators as bo
from constructel_bridge_tests.test_bridge19_names import project, sk  # noqa: F401
from constructel_bridge_tests.test_bridge1b_wiring import qgis_stub_path  # noqa: F401

PACKAGE = Path(bo.__file__).resolve().parent


def _pure_module(name: str, path: Path):
    """Module sans import qgis, charge hors du paquet i18n (dont __init__ lit
    QgsSettings) : utilisable des la collecte, sans stubs."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


lt = _pure_module("legend_translations_257", PACKAGE / "i18n" / "legend_translations.py")
STYLES = PACKAGE / "styles"
LANGS = ("fr", "en", "pt")

# Libelles des styles par defaut de public.layer_styles (base locale du
# 23/12/2026, migration 683 ; identiques aux styles/*.qml de Farois main
# apres la 690, qui ne change aucun libelle de la legende des cables),
# dans l'ordre du rendu. Regles imbriquees de structures a plat.
FAROIS_STYLE_LABELS = {
    "cables": [
        "Façade / aérien – À faire", "Façade / aérien – Pose planifiée", "Façade / aérien – Posé",
        "Façade / aérien – As-built", "Souterrain – À faire", "Souterrain – Pose planifiée",
        "Souterrain – Posé", "Souterrain – Soufflage planifié", "Souterrain – Soufflé", "Souterrain – As-built",
    ],
    # Style 691 (2.5.8) : regle parente « Réseau », puis « Drops (jusqu'au 1:1 000) ».
    "ducts": ["Réseau", "À faire", "Construction planifiée", "Construit", "As-built",
              "Drops (jusqu'au 1:1 000)"],
    "subducts": ["⚪ TODO", "🟡 BP (soufflage planifie)", "💨 Blown (souffle)", "✅ As-Built", "❓ Other"],
    "structures": [
        "Cabinet", "CAB — TODO", "CAB — Partially Spliced", "CAB — Spliced",
        "PDP / DP / Manhole", "MH — TODO", "MH — Partially Spliced", "MH — Spliced",
        "POC facade", "FP — TODO", "FP — CP", "FP — Constructed", "FP — SP", "FP — Spliced", "FP — MP",
        "FP — Measured",
        "POC underground", "POC — TODO", "POC — CP", "POC — Constructed", "POC — SP", "POC — Spliced",
        "POC — MP", "POC — Measured", "POC — As-Built",
        "Access Point", "Junction Point", "Drop Connection Point",
    ],
    "demand_points": ["N-HP - Not Home Passed", "LE - Loose End", "PD - Partial Delivery", "HP - Home Passed"],
    "trench_segments": [
        "Segments (hors drop)", "Segments drop (jusqu'au 1:1 000)",
        "A revoir (review_reason)", "TODO - a faire", "CP - planifie", "CONSTRUCTED - construit",
        "AS_BUILT - recole", "Autre statut",
    ],
    "zone_drop": ["📋 Planned", "🔧 Started", "✅ Constructed", "Autre statut ou sans statut"],
    "zone_distribution": [
        "📋 Planned", "🔧 Started", "✅ Constructed", "📦 Partially Delivered", "📐 HLD", "📏 LLD", "🏁 Delivered",
    ],
    "zone_pop": ["📋 Planned", "🔧 Started", "✅ Constructed", "📦 Partially Delivered", "Autre statut ou sans statut"],
    "zone_mro": ["📋 HLD", "📐 LLD", "🔧 Started", "✅ Delivered"],
    "frozen_zones": ["Zones figées en cours", "Zones figées à venir"],
    "worksites": ["Chantiers en cours ou à venir"],
}

# Styles deja entierement en francais : le francais les laisse tels quels.
FRENCH_STYLES = ("cables", "ducts", "frozen_zones", "worksites")

EMBEDDED_QML = {
    "cables": "cables.qml", "ducts": "ducts.qml", "subducts": "subducts.qml", "structures": "structures.qml",
    "demand_points": "demand_points.qml", "trench_segments": "trench_segments.qml",
    "zone_drop": "zone_drop.qml", "zone_distribution": "zone_distribution.qml", "zone_pop": "zone_pop.qml",
    "zone_mro": "zone_mro.qml", "frozen_zones": "osiris_frozen_zones.qml", "worksites": "osiris_worksites.qml",
}


SINGLE_SYMBOL = {"zone_mro", "zone_distribution"}


def qml_labels(path: Path) -> list[str]:
    """Libelles non vides des regles et categories du rendu d'un QML."""
    labels = []
    for renderer in ET.parse(path).getroot().iter("renderer-v2"):
        for node in renderer.iter():
            if node.tag in ("rule", "category") and node.get("label"):
                labels.append(node.get("label"))
    return labels


def translate(table, label, lang):
    return lt.translate_legend_label(table, label, lang) or label


# --- rendus factices (sous-ensemble de l'API QGIS) -------------------------------------


class FakeRule:
    def __init__(self, label, filter_exp="", children=()):
        self._label = label
        self._filter = filter_exp
        self._children = list(children)

    def label(self):
        return self._label

    def setLabel(self, label):  # noqa: N802
        self._label = label

    def filterExpression(self):  # noqa: N802
        return self._filter

    def children(self):
        return list(self._children)

    def descendants(self):
        out = []
        for child in self._children:
            out.append(child)
            out.extend(child.descendants())
        return out


class FakeRuleRenderer:
    def __init__(self, rules):
        self._root = FakeRule("", "", rules)

    def rootRule(self):  # noqa: N802
        return self._root

    def embeddedRenderer(self):  # noqa: N802
        return None

    def clone(self):
        return copy.deepcopy(self)

    def labels(self):
        return [rule.label() for rule in self._root.descendants()]

    def filters(self):
        return [rule.filterExpression() for rule in self._root.descendants()]


class FakeCategory:
    def __init__(self, value, label):
        self._value = value
        self._label = label

    def value(self):
        return self._value

    def label(self):
        return self._label


class FakeCategorizedRenderer:
    def __init__(self, attr, categories):
        self._attr = attr
        self._categories = [FakeCategory(v, label) for v, label in categories]

    def classAttribute(self):  # noqa: N802
        return self._attr

    def categories(self):
        # QGIS rend une copie : modifier une categorie passe par updateCategoryLabel.
        return [FakeCategory(c.value(), c.label()) for c in self._categories]

    def updateCategoryLabel(self, index, label):  # noqa: N802
        self._categories[index] = FakeCategory(self._categories[index].value(), label)
        return True

    def embeddedRenderer(self):  # noqa: N802
        return None

    def clone(self):
        return copy.deepcopy(self)

    def labels(self):
        return [c.label() for c in self._categories]

    def values(self):
        return [c.value() for c in self._categories]


class FakeWrapperRenderer:
    """Rendu enveloppe (polygones inverses, entites fusionnees)."""

    def __init__(self, embedded):
        self._embedded = embedded

    def embeddedRenderer(self):  # noqa: N802
        return self._embedded

    def setEmbeddedRenderer(self, renderer):  # noqa: N802
        self._embedded = renderer

    def clone(self):
        return copy.deepcopy(self)


def zone_pop_renderer():
    return FakeCategorizedRenderer("status", [
        ("PLANNED", "📋 Planned"), ("STARTED", "🔧 Started"), ("CONSTRUCTED", "✅ Constructed"),
        ("PARTIALLY_DELIVERED", "📦 Partially Delivered"), ("", "Autre statut ou sans statut"),
    ])


def structures_renderer():
    return FakeRuleRenderer([
        FakeRule("Cabinet", "\"structure_type\" = 'Cabinet'", [
            FakeRule("CAB — TODO", "\"status\" = 'TODO' OR \"status\" IS NULL"),
            FakeRule("CAB — Spliced", "\"status\" = 'SPLICED'"),
        ]),
        FakeRule("Access Point", "\"structure_type\" = 'Access Point'"),
        FakeRule("", "ELSE"),                           # regle sans libelle
        FakeRule("Mes POC a moi", "\"owner\" = 'moi'"),  # libelle saisi a la main
    ])


def styled(project, schema, table, renderer):
    layer = project.add_pg(schema, table)
    layer._renderer = renderer
    return layer


# --- table de traduction ----------------------------------------------------------------


def test_covers_the_operator_layers_and_two_osiris_layers():
    assert set(lt.LEGEND_LABELS) == set(bo.OPERATOR_TABLES) | {"frozen_zones", "worksites"}
    assert lt.legend_table("v_frozen_zones_communs") == "frozen_zones"   # repli du catalogue (2.1.1)
    assert lt.legend_table("cables") == "cables"
    assert lt.legend_table("interventions") is None and lt.legend_table(None) is None


@pytest.mark.parametrize("table", sorted(lt.LEGEND_LABELS))
def test_entries_are_complete_and_unambiguous(table):
    seen = {}
    for entry in lt.LEGEND_LABELS[table]:
        assert all(entry[lang].strip() for lang in LANGS), entry
        for text in {*(entry[lang] for lang in LANGS), *entry["aliases"]}:
            # Un texte = une seule entree de la couche, sinon PT -> FR devinerait.
            assert seen.setdefault(text, id(entry)) == id(entry), (table, text)


@pytest.mark.parametrize("table", sorted(FAROIS_STYLE_LABELS))
def test_every_farois_style_label_is_known(table):
    lookup = lt.legend_lookup(table)
    assert [label for label in FAROIS_STYLE_LABELS[table] if label not in lookup] == []


@pytest.mark.parametrize("table", sorted(EMBEDDED_QML))
def test_every_embedded_qml_label_is_known(table):
    lookup = lt.legend_lookup(table)
    labels = qml_labels(STYLES / EMBEDDED_QML[table])
    # zone_mro et zone_distribution : symbole unique depuis la mig 691, aucun libelle.
    assert (labels or table in SINGLE_SYMBOL) and [label for label in labels if label not in lookup] == []


@pytest.mark.parametrize("table", sorted(FAROIS_STYLE_LABELS))
def test_round_trip_fr_pt_fr_and_through_english(table):
    for label in FAROIS_STYLE_LABELS[table]:
        fr = translate(table, label, "fr")
        pt = translate(table, fr, "pt")
        en = translate(table, pt, "en")
        assert translate(table, pt, "fr") == fr
        assert translate(table, en, "fr") == fr
        assert translate(table, en, "pt") == pt
        assert translate(table, fr, "fr") == fr   # deja en francais : rien a faire
        assert lt.translate_legend_label(table, fr, "fr") is None


@pytest.mark.parametrize("table", FRENCH_STYLES)
def test_french_styles_stay_as_stored(table):
    assert [translate(table, label, "fr") for label in FAROIS_STYLE_LABELS[table]] == FAROIS_STYLE_LABELS[table]


def test_the_mixed_legend_of_the_23_12_report_is_french_in_french():
    assert translate("zone_pop", "📋 Planned", "fr") == "📋 Planifié"
    assert translate("zone_pop", "🔧 Started", "fr") == "🔧 Démarré"
    assert translate("trench_segments", "TODO - a faire", "fr") == "TODO - à faire"
    assert translate("subducts", "⚪ TODO", "fr") == "⚪ À faire"
    assert translate("structures", "CAB — Partially Spliced", "fr") == "CAB — Partiellement épissé"
    assert translate("demand_points", "PD - Partial Delivery", "fr") == "PD - Livraison partielle"
    assert translate("ducts", "Construit", "pt") == "Construído"
    assert translate("cables", "Souterrain – Soufflé", "en") == "Underground – Blown"


def test_unknown_label_is_left_alone():
    assert lt.translate_legend_label("zone_pop", "Mes zones", "pt") is None
    assert lt.translate_legend_label("zone_pop", "", "pt") is None


# --- application aux couches ------------------------------------------------------------


def test_categorized_labels_follow_the_language_values_untouched(sk, project):
    layer = styled(project, "wyre", "zone_pop", zone_pop_renderer())
    values = layer.renderer().values()

    assert sk.apply_legend_labels(layer, "pt") is True
    assert layer.renderer().labels() == [
        "📋 Planeado", "🔧 Iniciado", "✅ Construído", "📦 Parcialmente entregue", "Outro estado ou sem estado",
    ]
    assert layer.renderer().values() == values
    assert layer.repaints == 1


def test_rule_labels_follow_the_language_filters_untouched(sk, project):
    layer = styled(project, "orange", "structures", structures_renderer())
    filters = layer.renderer().filters()

    assert sk.apply_legend_labels(layer, "fr") is True
    assert layer.renderer().labels() == [
        "Armoire", "CAB — À faire", "CAB — Épissé", "Point d'accès", "", "Mes POC a moi",
    ]
    assert layer.renderer().filters() == filters


def test_renderer_is_replaced_by_a_clone_only_when_a_label_changes(sk, project):
    original = zone_pop_renderer()
    layer = styled(project, "wyre", "zone_pop", original)

    assert sk.apply_legend_labels(layer, "en") is True        # « Autre statut ou sans statut »
    assert layer.renderer() is not original and original.labels()[4] == "Autre statut ou sans statut"
    assert sk.apply_legend_labels(layer, "en") is False       # deja en anglais
    assert len(layer.renderers_set) == 1 and layer.repaints == 1


def test_fr_pt_fr_gives_back_the_starting_legend(sk, project):
    zones = styled(project, "wyre", "zone_pop", zone_pop_renderer())
    structures = styled(project, "wyre", "structures", structures_renderer())
    sk.apply_all_translations("fr")
    start = (zones.renderer().labels(), structures.renderer().labels())

    sk.apply_all_translations("pt")
    assert zones.renderer().labels()[0] == "📋 Planeado"
    assert structures.renderer().labels()[0] == "Armário"
    sk.apply_all_translations("en")
    sk.apply_all_translations("fr")
    assert (zones.renderer().labels(), structures.renderer().labels()) == start


def test_osiris_layers_and_catalog_fallback_view(sk, project):
    frozen = styled(project, "osiris", "v_frozen_zones_communs", FakeRuleRenderer([
        FakeRule("Zones figées en cours", "coalesce(\"start_date\" <= now(), true)"),
        FakeRule("Zones figées à venir", "coalesce(\"start_date\" > now(), false)"),
    ]))
    worksites = styled(project, "osiris", "worksites", FakeRuleRenderer([
        FakeRule("Chantiers en cours ou à venir", "true"),
    ]))
    sk.apply_all_translations("pt")
    assert frozen.renderer().labels() == ["Zonas congeladas em vigor", "Zonas congeladas previstas"]
    assert worksites.renderer().labels() == ["Obras em curso ou previstas"]


def test_layer_added_later_is_translated(sk, project):
    layer = styled(project, "wyre", "zone_drop", FakeCategorizedRenderer("status", [("PLANNED", "📋 Planned")]))
    sk.apply_to_layer(layer, "fr")
    assert layer.renderer().labels() == ["📋 Planifié"]


def test_embedded_renderer_is_translated(sk, project):
    layer = styled(project, "wyre", "zone_mro", FakeWrapperRenderer(
        FakeCategorizedRenderer("status", [("DELIVERED", "✅ Delivered")])))
    assert sk.apply_legend_labels(layer, "fr") is True
    assert layer.renderer().embeddedRenderer().labels() == ["✅ Livré"]


def test_layers_without_translation_are_left_alone(sk, project):
    other = styled(project, "chantier", "interventions", FakeCategorizedRenderer("status", [("A", "📋 Planned")]))
    bare = project.add_pg("wyre", "cables")             # aucun rendu
    unknown = styled(project, "wyre", "ducts", object())  # rendu d'un autre type
    for layer in (other, bare, unknown):
        assert sk.apply_legend_labels(layer, "pt") is False
    assert other.renderer().labels() == ["📋 Planned"]
    assert "renderers_set" not in vars(other) and "renderers_set" not in vars(unknown)


def test_a_file_layer_named_like_a_table_is_left_alone(sk, project):
    """Seule la table PostgreSQL de la source compte, jamais le nom : un
    shapefile « cables » d'un projet personnel garde ses libelles."""
    from constructel_bridge_tests.fakes19 import FakeLayer

    shapefile = FakeLayer("/data/cables.shp", "cables", "ogr")
    shapefile._renderer = FakeRuleRenderer([FakeRule("Souterrain – Posé", "true")])
    project.addMapLayer(shapefile, False)
    assert sk.apply_legend_labels(shapefile, "pt") is False
    assert shapefile.renderer().labels() == ["Souterrain – Posé"]


def test_a_failing_renderer_does_not_stop_the_other_layers(sk, project):
    class Broken:
        def clone(self):
            raise RuntimeError("rendu d'une extension")

    broken = styled(project, "wyre", "ducts", Broken())
    zones = styled(project, "wyre", "zone_pop", zone_pop_renderer())
    assert sk.apply_legend_labels(broken, "pt") is False
    sk.apply_all_translations("pt")
    assert zones.renderer().labels()[0] == "📋 Planeado"
    assert zones.name() == "Zonas POP"


def test_nothing_is_written_to_layer_styles():
    """Le Bridge lit public.layer_styles, n'y ecrit jamais : ni sauvegarde de
    style en base, ni requete d'ecriture sur cette table."""
    for path in PACKAGE.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "saveStyleToDatabase" not in text, path
        for statement in ("INSERT INTO public.layer_styles", "UPDATE public.layer_styles",
                          "DELETE FROM public.layer_styles"):
            assert statement.lower() not in text.lower(), (path, statement)
