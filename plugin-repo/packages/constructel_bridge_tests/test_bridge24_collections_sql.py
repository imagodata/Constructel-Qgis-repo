"""Bridge 2.4 (collections, PR A, tâche 1) : noms SQL de la migration 629
concentrés dans un seul module, détection par capacité."""
from __future__ import annotations

import ast
from pathlib import Path

from constructel_bridge import bridge_collections_sql as sql

PLUGIN_DIR = Path(__file__).resolve().parents[1] / "constructel_bridge"


def _rows_629(**overrides):
    rows = [("f", name, overrides.get(name, True)) for name in sql.FN.values()]
    rows.append(("s", sql.DETECT_SIGNATURE, overrides.get("signature", True)))
    return rows


def test_noms_sql_concentres_dans_un_seul_module():
    for path in PLUGIN_DIR.rglob("*.py"):
        if path.name != "bridge_collections_sql.py":
            text = path.read_text(encoding="utf-8")
            assert "fn_processing_" not in text and "PRES_" not in text, path.name


def test_base_629_toutes_capacites():
    caps = sql.parse_caps(_rows_629())
    assert (caps.read, caps.publish, caps.manage) == (True, True, True)


def test_base_628_seule_rien():
    rows = [("f", "fn_processing_resources_visible", True), ("f", "fn_processing_resource_save", True),
            ("f", "fn_processing_resource_fetch", True), ("f", "fn_processing_resource_delete", True),
            ("s", sql.DETECT_SIGNATURE, False)]
    assert sql.parse_caps(rows) == sql.NO_COLLECTION_CAPS


def test_signature_629_absente_rien_meme_si_les_noms_existent():
    assert sql.parse_caps(_rows_629(signature=False)) == sql.NO_COLLECTION_CAPS
    assert sql.parse_caps([r for r in _rows_629() if r[0] != "s"]) == sql.NO_COLLECTION_CAPS


def test_fonction_sans_execute_ne_compte_pas():
    caps = sql.parse_caps(_rows_629(**{sql.FN["collection_create"]: False}))
    assert caps.read and not caps.publish and not caps.manage


def test_lignes_illisibles_ignorees():
    assert sql.parse_caps([None, (), ("f",)]) == sql.NO_COLLECTION_CAPS
    assert sql.parse_caps(None) == sql.NO_COLLECTION_CAPS


def test_requete_de_detection():
    assert sql.DETECT_QUERY.startswith("SELECT /* bridge:collections_caps */")
    assert "fn_processing_" not in sql.DETECT_QUERY and "to_regprocedure(%s" in sql.DETECT_QUERY
    params = sql.detect_params()
    assert params[0] == sql.DETECT_SIGNATURE == "projet.fn_processing_collections_visible(uuid)"
    assert sorted(params[1]) == sorted(sql.FN.values())


def test_requetes_qualifiees_sans_delegation():
    queries = [v for k, v in vars(sql).items() if k.endswith("_QUERY")]
    assert len(queries) == 19
    for q in queries:
        assert q.startswith("SELECT") and "p_as_user" not in q
    for k, v in vars(sql).items():
        if k.endswith("_QUERY") and k != "DETECT_QUERY":
            assert "projet.fn_processing_" in v, k
    assert sql.SAVE_QUERY.count("%s") == 9 and "%s::uuid)" in sql.SAVE_QUERY   # p_collection_id en dernier
    assert sql.CREATE_QUERY.count("%s") == 4 and sql.UPDATE_QUERY.count("%s") == 4
    assert sql.MEMBERS_SET_QUERY.count("%s") == 3


def test_noms_du_contrat_629():
    assert sql.FN["members_list"] == "fn_processing_collection_members_list"
    assert sql.FN["collections_visible"] == "fn_processing_collections_visible"
    assert sql.FN["collection_items"] == "fn_processing_collection_items"
    assert set(sql.REQUIRED_MANAGE) == set(sql.FN)
    assert "updated_by_user_id" in sql.RESOURCE_COLUMNS and "collection_ids" in sql.RESOURCE_COLUMNS
    assert "widened" in sql.ITEM_COLUMNS and "can_add" in sql.COLLECTION_COLUMNS


def test_hints_du_contrat_629():
    assert {"PRES_NOT_CONTRIBUTOR", "PRES_COLL_NOT_FOUND", "PRES_COLL_NOT_OWNER", "PRES_NOT_ELIGIBLE",
            "PRES_NAME_EXISTS", "PRES_VERSION_CONFLICT", "QGISP_NOT_NOMINATIVE", "PRES_NOT_ATTACHED",
            "PRES_SUCCESSOR_NOT_ELIGIBLE"} <= set(sql.HINT_STATUS)
    assert sql.HINT_STATUS["PRES_NOT_CONTRIBUTOR"] == sql.STATUS_NOT_CONTRIBUTOR
    assert sql.HINT_STATUS["PRES_COLL_NOT_FOUND"] == sql.STATUS_GONE
    assert sql.HINT_NAME_EXISTS == "PRES_NAME_EXISTS"


def test_module_sans_qt():
    tree = ast.parse((PLUGIN_DIR / "bridge_collections_sql.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert not any(a.name.startswith(("qgis", "PyQt")) for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert not (node.module or "").startswith(("qgis", "PyQt"))
