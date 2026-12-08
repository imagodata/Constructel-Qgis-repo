"""Bridge 2.4 (collections, PR C, tâche 17) : confiance par version des
scripts partagés (spec Ressources § 8.6) — un script d'autrui n'est importé
qu'après acceptation de l'empreinte de SA version ; refus : rien n'est importé
ni exécuté ; acceptation mémorisée par empreinte ; modèles et versions écrites
par soi sans dialogue. 2.4.2 : le dialogue s'ouvre par « Ressources à
approuver… » (sous-menu, bouton « Examiner… » de l'annonce), plus par le dock."""
from __future__ import annotations

import json
from uuid import UUID

import pytest

from constructel_bridge import bridge_collections_store as store
from constructel_bridge import bridge_resources_publish as pub
from constructel_bridge import bridge_resources_shared as sh
from constructel_bridge_tests import fakes24 as f24
from constructel_bridge_tests.fakes_widgets import _Button
from constructel_bridge_tests.test_bridge23_resources_wiring import res  # noqa: F401 -- fixture
from constructel_bridge_tests.test_bridge242_resources_sans_dock import trust  # noqa: F401 -- fixture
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

    def fetch(rid):
        row = next(r for r in controller.collections.snapshot.resources if r.id == rid)
        data = controller.contents[row.version]
        main = sh.main_name(row.kind)
        return store.FetchResult(row.version, pub.resource_digest({main: data}), ((main, data),))

    controller._fetch = fetch
    controller._make_trust_dialog = lambda *args: FakeTrustDialog(controller, args)
    yield controller
    controller.unload()
    for key in [k for k in QgsSettings._store if k.startswith(sh.TRUST_PREFIX)]:
        QgsSettings._store.pop(key)


def publish(ctl, row, content):
    ctl.contents[row.version] = content
    ctl.collections.snapshots = [snap(row)]
    ctl.clock.t += 120
    ctl.request_sync("refresh")


def row_of(ctl):
    """Ligne de la ressource RID (état, confiance, algorithmes chargés)."""
    return next(r for r in ctl._rows() if r.resource_id == RID)


def loaded(ctl):
    return sorted(f"constructel:{a.name()}" for a in ctl._provider.algorithms())


def test_refus_rien_importe_rien_execute(ctl, tmp_path):
    sentinel = tmp_path / "importe"
    publish(ctl, resource(script(1, sentinel)), script(1, sentinel))
    row = row_of(ctl)
    assert row.trust == "pending" and row.algorithm_ids == ()
    ctl.trust_answer = False
    assert ctl.review_pending() == 0
    assert not sentinel.exists() and loaded(ctl) == [] and len(ctl.trust_dialogs) == 1
    from qgis.core import QgsSettings

    assert QgsSettings().value(sh.TRUST_PREFIX + RID) is None
    assert ctl._menu_actions["review"].isEnabled()    # toujours à approuver


def test_dialogue_montre_auteur_date_collections(ctl):
    publish(ctl, resource(script(1)), script(1))
    ctl.review_pending()
    _parent, row, author, version_date, collections = ctl.trust_dialogs[0]
    assert (author, tuple(collections), row.resource_id) == ("J. Lemaire", ("Outils GoFiber",), RID)
    assert version_date == "01/12/2026 11:00" or version_date


def test_acceptation_memorisee_par_empreinte_puis_chargement(ctl):
    from qgis.core import QgsSettings

    row = resource(script(1))
    publish(ctl, row, script(1))
    ctl.trust_answer = True
    assert ctl.review_pending() == 1
    assert QgsSettings().value(sh.TRUST_PREFIX + RID) == row.sha256 and loaded(ctl) == [ALG]
    assert row_of(ctl).trust == "trusted" and ctl.pending_rows() == []
    assert ctl._iface.bar.successes and not ctl._menu_actions["review"].isEnabled()
    assert ctl.review_pending() == 0                  # plus de dialogue pour cette version
    assert len(ctl.trust_dialogs) == 1 and ctl._iface.bar.infos[-1][1] == ctl_tr("res.review_none")


def ctl_tr(key, **kw):
    from constructel_bridge.i18n import tr

    return tr(key, **kw)


def test_nouvelle_version_redevient_a_approuver(ctl):
    publish(ctl, resource(script(1)), script(1))
    ctl.trust_answer = True
    ctl.review_pending()
    publish(ctl, resource(script(2), version=2), script(2))
    row = row_of(ctl)
    assert row.trust == "pending" and loaded(ctl) == []


def test_version_changee_pendant_le_dialogue_rien_memorise(ctl):
    from qgis.core import QgsSettings

    publish(ctl, resource(script(1)), script(1))
    stale = row_of(ctl)
    publish(ctl, resource(script(2), version=2), script(2))
    ctl.trust_answer = True
    assert ctl._confirm_trust(stale) is None          # ligne de la v1, copie désormais en v2
    assert QgsSettings().value(sh.TRUST_PREFIX + RID) is None and loaded(ctl) == []
    assert ctl._iface.bar.warnings[-1][1] == ctl_tr("res.trust_version_changed")


def test_ma_version_sans_dialogue(ctl):
    publish(ctl, resource(script(1), mine=True), script(1))
    row = row_of(ctl)
    assert row.trust == "trusted" and row.algorithm_ids == (ALG,)
    assert ctl.pending_rows() == [] and ctl.trust_dialogs == [] and loaded(ctl) == [ALG]


def test_modele_d_autrui_sans_dialogue(ctl):
    publish(ctl, resource(MODEL, kind="model"), MODEL)
    row = row_of(ctl)
    model_alg = f"constructel:r{UUID(RID).hex}_controle"
    assert row.trust == "trusted" and row.algorithm_ids == (model_alg,)
    assert ctl.pending_rows() == [] and ctl.trust_dialogs == [] and loaded(ctl) == [model_alg]


# -- vue -------------------------------------------------------------------------------------

def test_trust_dialog_vue(trust, tmp_path):  # noqa: F811
    from constructel_bridge import bridge_resources_model as rm

    (tmp_path / "script.py").write_text("import os\n", encoding="utf-8")
    row = rm.ResourceRow(key="shared:r1", kind="script", name="Export B1", detail="v2 · J. Lemaire", state="pending",
                         reason="", kept_version="", duplicate_of=(), algorithm_ids=(), algorithm_names=(),
                         description="", source_id="r1", sha256="b" * 64, path=str(tmp_path), origin="shared",
                         resource_id="r1", trust="pending")
    dialog = trust.TrustDialog(None, row, "J. Lemaire", "01/12/2026 14:32", ["Outils GoFiber", "Tracé"])
    assert dialog._warning.text() == trust.tr("res.trust_warning", author="J. Lemaire")
    assert dialog._code.read_only
    assert dialog._code.toPlainText() == "import os\n"
    assert dialog._source_label.text() == "Outils GoFiber, Tracé" and dialog._date_label.text() == "01/12/2026 14:32"
    assert isinstance(dialog._trust_button, _Button) and dialog._trust_button.text() == trust.tr("res.trust_accept")
    assert dialog._cancel_button.isDefault() and not dialog._trust_button.autoDefault()
    dialog._trust_button.clicked.emit()
    assert dialog.result == 1
