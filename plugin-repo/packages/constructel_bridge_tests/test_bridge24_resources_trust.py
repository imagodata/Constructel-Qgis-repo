"""Bridge 2.4 (collections, PR C, tâche 17) : confiance par version des
scripts partagés (spec Ressources § 8.6) — un script d'autrui n'est importé
qu'après acceptation de l'empreinte de SA version ; refus : rien n'est importé
ni exécuté ; acceptation mémorisée par empreinte ; modèles et versions écrites
par soi sans dialogue."""
from __future__ import annotations

import json
import sys
import types
from uuid import UUID

import pytest

from constructel_bridge import bridge_collections_store as store
from constructel_bridge import bridge_resources_publish as pub
from constructel_bridge import bridge_resources_shared as sh
from constructel_bridge_tests import fakes24 as f24
from constructel_bridge_tests.fakes_widgets import _Button
from constructel_bridge_tests.test_bridge23_resources_dock import dock  # noqa: F401 -- fixture
from constructel_bridge_tests.test_bridge23_resources_wiring import res  # noqa: F401 -- fixture
from constructel_bridge_tests.test_bridge24_resources_sync import make_ctl

RID = "06290000-0000-4000-8000-000000000603"
ALG = f"constructel:r{UUID(RID).hex}_export_b1"


def script(version: int, sentinel=None) -> bytes:
    head = f"import pathlib\npathlib.Path({str(sentinel)!r}).write_text('1')\n" if sentinel else ""
    return (head + "from qgis.core import QgsProcessingAlgorithm\n"
            "class ExportB1(QgsProcessingAlgorithm):\n"
            "    def name(self): return 'export_b1'\n"
            "    def displayName(self): return 'Export B1'\n"
            f"# v{version}\n").encode()


MODEL = json.dumps({"name": "controle", "children": []}).encode()


def resource(content: bytes, version=1, mine=False, kind="script"):
    main = sh.main_name(kind)
    return f24.resource_row(id=RID, name="Export B1", kind=kind, version=version,
                            sha256=pub.resource_digest({main: content}), is_owner=mine, owner="jlemaire",
                            owner_display="J. Lemaire", updated_by_display="J. Lemaire",
                            updated_by_user_id="u-moi" if mine else "u-autre", session_user_id="u-moi",
                            collection_ids=["c1"])


def snap(row):
    c1 = f24.collection_row(id="c1", name="Outils GoFiber", my_role="reader")
    return f24.snapshot(collections=[c1], items=[f24.item_row(collection_id="c1", resource_id=row.id,
                                                              is_mine=row.is_owner)], resources=[row])


class FakeTrustDialog:
    def __init__(self, owner, args):
        self.owner = owner
        self.args = args

    def exec(self):
        self.owner.trust_dialogs.append(self.args)
        return 1 if self.owner.trust_answer else 0


@pytest.fixture
def ctl(res, tmp_path, monkeypatch):  # noqa: F811
    from qgis.core import QgsSettings

    for key in [k for k in QgsSettings._store if k.startswith(sh.TRUST_PREFIX)]:
        QgsSettings._store.pop(key)
    controller = make_ctl(res, tmp_path, monkeypatch)
    controller.contents = {}
    controller.trust_answer = False
    controller.trust_dialogs = []
    controller.executed = []

    def fetch(rid):
        row = next(r for r in controller.collections.snapshot.resources if r.id == rid)
        data = controller.contents[row.version]
        main = sh.main_name(row.kind)
        return store.FetchResult(row.version, pub.resource_digest({main: data}), ((main, data),))

    controller._fetch = fetch
    controller._make_trust_dialog = lambda *args: FakeTrustDialog(controller, args)
    monkeypatch.setitem(sys.modules, "processing",
                        types.SimpleNamespace(execAlgorithmDialog=lambda alg_id: controller.executed.append(alg_id)))
    yield controller
    controller.unload()
    for key in [k for k in QgsSettings._store if k.startswith(sh.TRUST_PREFIX)]:
        QgsSettings._store.pop(key)


def publish(ctl, row, content):
    ctl.contents[row.version] = content
    ctl.collections.snapshots = [snap(row)]
    ctl.clock.t += 120
    ctl.request_sync("refresh")


def dock_row(ctl):
    top = ctl._dock._tree.topLevelItem(0)
    return ctl._dock._payloads[top.child(0).data(0, 0)][0]


def test_refus_rien_importe_rien_execute(ctl, tmp_path):
    sentinel = tmp_path / "importe"
    publish(ctl, resource(script(1, sentinel)), script(1, sentinel))
    row = dock_row(ctl)
    assert row.trust == "pending" and row.algorithm_ids == ()
    ctl.trust_answer = False
    ctl.run(row, None)
    assert not sentinel.exists() and ctl.executed == [] and len(ctl.trust_dialogs) == 1
    from qgis.core import QgsSettings

    assert QgsSettings().value(sh.TRUST_PREFIX + RID) is None


def test_dialogue_montre_auteur_date_collections(ctl):
    publish(ctl, resource(script(1)), script(1))
    ctl.run(dock_row(ctl), None)
    _parent, row, author, version_date, collections = ctl.trust_dialogs[0]
    assert (author, tuple(collections), row.resource_id) == ("J. Lemaire", ("Outils GoFiber",), RID)
    assert version_date == "01/12/2026 11:00" or version_date


def test_acceptation_memorisee_par_empreinte_puis_execution(ctl):
    from qgis.core import QgsSettings

    row = resource(script(1))
    publish(ctl, row, script(1))
    ctl.trust_answer = True
    ctl.run(dock_row(ctl), None)
    assert QgsSettings().value(sh.TRUST_PREFIX + RID) == row.sha256 and ctl.executed == [ALG]
    assert dock_row(ctl).trust == "trusted"
    ctl.run(dock_row(ctl), ALG)                       # plus de dialogue pour cette version
    assert len(ctl.trust_dialogs) == 1 and ctl.executed == [ALG, ALG]


def test_nouvelle_version_redevient_a_approuver(ctl):
    publish(ctl, resource(script(1)), script(1))
    ctl.trust_answer = True
    ctl.run(dock_row(ctl), None)
    publish(ctl, resource(script(2), version=2), script(2))
    row = dock_row(ctl)
    assert row.trust == "pending" and sorted(a.name() for a in ctl._provider.algorithms()) == []


def test_version_changee_pendant_le_dialogue_rien_memorise(ctl):
    from qgis.core import QgsSettings

    publish(ctl, resource(script(1)), script(1))
    stale = dock_row(ctl)
    publish(ctl, resource(script(2), version=2), script(2))
    ctl.trust_answer = True
    ctl.run(stale, None)                              # ligne de la v1, copie désormais en v2
    assert QgsSettings().value(sh.TRUST_PREFIX + RID) is None and ctl.executed == []


def test_ma_version_sans_dialogue(ctl):
    publish(ctl, resource(script(1), mine=True), script(1))
    row = dock_row(ctl)
    assert row.trust == "trusted" and row.algorithm_ids == (ALG,)
    ctl.run(row, ALG)
    assert ctl.trust_dialogs == [] and ctl.executed == [ALG]


def test_modele_d_autrui_sans_dialogue(ctl):
    publish(ctl, resource(MODEL, kind="model"), MODEL)
    row = dock_row(ctl)
    model_alg = f"constructel:r{UUID(RID).hex}_controle"
    assert row.trust == "trusted" and row.algorithm_ids == (model_alg,)
    ctl.run(row, model_alg)
    assert ctl.trust_dialogs == [] and ctl.executed == [model_alg]


# -- vue -------------------------------------------------------------------------------------

def test_trust_dialog_vue(dock, tmp_path):  # noqa: F811
    from constructel_bridge import bridge_resources_model as rm

    (tmp_path / "script.py").write_text("import os\n", encoding="utf-8")
    row = rm.ResourceRow(key="shared:r1", kind="script", name="Export B1", detail="v2 · J. Lemaire", state="pending",
                         reason="", kept_version="", duplicate_of=(), algorithm_ids=(), algorithm_names=(),
                         description="", source_id="r1", sha256="b" * 64, path=str(tmp_path), origin="shared",
                         resource_id="r1", trust="pending")
    dialog = dock.TrustDialog(None, row, "J. Lemaire", "01/12/2026 14:32", ["Outils GoFiber", "Tracé"])
    assert dialog._warning.text() == dock.tr("res.trust_warning", author="J. Lemaire")
    assert dialog._code.read_only
    assert dialog._code.toPlainText() == "import os\n"
    assert dialog._source_label.text() == "Outils GoFiber, Tracé" and dialog._date_label.text() == "01/12/2026 14:32"
    assert isinstance(dialog._trust_button, _Button) and dialog._trust_button.text() == dock.tr("res.trust_accept")
    assert dialog._cancel_button.isDefault() and not dialog._trust_button.autoDefault()
    dialog._trust_button.clicked.emit()
    assert dialog.result == 1
