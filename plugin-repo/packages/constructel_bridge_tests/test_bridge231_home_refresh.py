"""Bridge 2.3.1 : fenetre d'accueil restee ouverte pendant une inactivite ou
une deconnexion.

Symptome de production (02/12, plusieurs utilisateurs, 2.3.0) : la fenetre
d'accueil reste ouverte pendant une pause ; ensuite les projets QGIS (page
Projets) et les projets metier (Charger, etape Perimetre) ne sont plus
recharges -- listes vides ou perimees, sans message -- jusqu'a fermer puis
rouvrir la fenetre. Cause : la connexion n'etait verifiee (et rouverte) qu'a
l'OUVERTURE de la fenetre ; ses pages, construites une fois, n'etaient jamais
relues apres une reconnexion silencieuse.

Plugin reel sur un faux psycopg2 (socket mort : ``closed == 0`` et chaque
requete leve OperationalError), fenetre sur les doublures de widgets.
"""
from __future__ import annotations

import pytest

from constructel_bridge_tests.test_bridge18_connect import _refused
from constructel_bridge_tests.test_bridge18_layers import pi  # noqa: F401  (fixture)
from constructel_bridge_tests.test_bridge19_checkin import onb  # noqa: F401  (fixture)
from constructel_bridge_tests.test_bridge20_home import home  # noqa: F401  (fixture)
from constructel_bridge_tests.test_bridge23_reconnect import VISIBLE_ROW, _nominal


def _visible(name):
    return (name,) + VISIBLE_ROW[1:]


@pytest.fixture
def opened(home, bp18, monkeypatch, tmp_path):  # noqa: F811
    """(plugin, appels connect(), connexions, curseur, fenetre) : session
    nominative saine, accueil ouvert sur la page Projets."""
    from qgis.PyQt.QtCore import QTimer

    def factory(outcomes=(), page="projects"):
        plugin, calls, conns, cursor = _nominal(bp18, monkeypatch, tmp_path, outcomes=outcomes)
        plugin._home_plugin_summary = lambda: None
        plugin._home_checkin_state = lambda _summary: None
        QTimer._pending = []
        dialog = home.HomeDialog(plugin._home_actions(), None, page=page)
        plugin._home_dialog = dialog
        return plugin, calls, conns, cursor, dialog

    return factory


def _names(page):
    return [entry[1].name if entry[0] == "qgis" else entry[2] for entry in page._entries]


def _pause(dialog, seconds=61):
    """La derniere verification de la connexion date de *seconds* secondes."""
    if hasattr(type(dialog), "SESSION_CHECK_INTERVAL"):   # absent avant le correctif
        dialog._checked_at -= seconds


def _activate(dialog):
    """La fenetre redevient active (evenement WindowActivate de Qt)."""
    getattr(dialog, "_on_activated", lambda: None)()


def _serve(monkeypatch, cursor, name):
    """La base sert desormais le projet QGIS *name* (modifie pendant la pause)."""
    from constructel_bridge import bridge_qgis_store as qgis_store

    original = type(cursor).execute

    def execute(self, sql, params=None):
        if sql == qgis_store.VISIBLE_QUERY:
            self.executed.append((sql, params))
            self._one, self._all = None, [_visible(name)]
            return
        original(self, sql, params)

    monkeypatch.setattr(type(cursor), "execute", execute)


# --- reproduction du bug -------------------------------------------------------------------


def test_fenetre_reactivee_apres_une_pause_relit_les_listes_apres_reconnexion(opened, monkeypatch):
    from qgis.PyQt.QtCore import QTimer

    plugin, calls, conns, cursor, dialog = opened()
    assert "Mon projet" in _names(dialog._pages["projects"])

    # Pause : la connexion meurt sans que psycopg2 le sache, la base change.
    conns[0].dead = True
    _serve(monkeypatch, cursor, "Projet du matin")
    _pause(dialog)

    _activate(dialog)                          # la fenetre redevient active
    QTimer.run_pending()

    assert len(calls) == 2                     # reconnexion
    page = dialog._pages["projects"]
    assert "Projet du matin" in _names(page)   # listes relues apres reconnexion
    assert dialog._current == "projects"


def test_changement_de_page_apres_une_pause_relit_les_listes(opened, monkeypatch):
    from qgis.PyQt.QtCore import QTimer

    plugin, calls, conns, cursor, dialog = opened()
    dialog.show_page("load")
    conns[0].dead = True
    _serve(monkeypatch, cursor, "Projet du matin")
    _pause(dialog)

    dialog._on_row_changed(1)                  # clic sur « Projets QGIS »
    QTimer.run_pending()

    assert len(calls) == 2
    assert dialog._current == "projects"
    assert "Projet du matin" in _names(dialog._pages["projects"])


def test_reconnexion_impossible_message_en_direct_jamais_une_liste_vide(opened, home):  # noqa: F811
    from qgis.PyQt.QtCore import QTimer

    plugin, calls, conns, _cursor, dialog = opened(outcomes=[_refused()])
    conns[0].dead = True
    _pause(dialog)

    _activate(dialog)
    QTimer.run_pending()

    expected = plugin._connection_error
    assert expected.startswith(home.tr("conn.lost_failed", error="§").split("§")[0])
    page = dialog._pages["projects"]
    assert page._message.text() == expected
    assert len(calls) == 2                     # une seule tentative


# --- regles du rafraichissement (fenetre sur actions journalisees) -----------------------------


def _logged(home, **kwargs):  # noqa: F811
    """Fenetre de test_bridge20_home (``dialog.log``) dont les actions
    verifient la connexion (``check_session`` journalise) ; ``dialog.error``
    = message de connexion perdue lu en direct."""
    import dataclasses

    from qgis.PyQt.QtCore import QTimer

    from constructel_bridge_tests.test_bridge20_home import _open

    QTimer._pending = []
    dialog = _open(home, **kwargs)
    dialog.error = [""]
    dialog.actions = dataclasses.replace(
        dialog.actions,
        check_session=lambda: dialog.log.append("check_session") or True,
        connection_error=lambda: dialog.error[-1])
    for page in dialog._pages.values():
        page._actions = dialog.actions
    del dialog.log[:]
    return dialog


def _run():
    from qgis.PyQt.QtCore import QTimer

    QTimer.run_pending()


def test_activation_sans_pause_ne_verifie_ni_ne_redessine(home):  # noqa: F811
    dialog = _logged(home, page="projects")
    page = dialog._pages["projects"]

    dialog._on_activated()
    dialog._on_row_changed(0)
    _run()

    assert "check_session" not in dialog.log and "snapshot" not in dialog.log
    assert page.deleted is False


def test_session_saine_apres_une_pause_verifiee_sans_redessin(home):  # noqa: F811
    # Revue : redessiner a chaque retour apres 60 s perdait la recherche, la
    # selection et le message d'un partage tout juste enregistre.
    dialog = _logged(home, page="projects")
    page = dialog._pages["projects"]
    page._search.setText("Ixe")
    page._feedback.setText("Partage enregistre")
    _pause(dialog)

    dialog._on_activated()
    assert dialog.log == []                    # differe : jamais pendant l'evenement
    _run()

    assert dialog.log == ["check_session"]
    assert dialog._pages["projects"] is page and page._search.text() == "Ixe"
    assert page._feedback.text() == "Partage enregistre"


def test_message_de_connexion_change_redessin_page_et_choix_de_charger_gardes(home):  # noqa: F811
    dialog = _logged(home)
    load = dialog._pages["load"]
    load._selection.set_tiles(("cables",))
    choice = load.current_choice()
    _pause(dialog)

    def check():
        dialog.log.append("check_session")
        dialog.error.append("Connexion perdue : timeout expired")
        return False

    dialog.actions = __import__("dataclasses").replace(dialog.actions, check_session=check)
    dialog._on_activated()
    _run()

    assert dialog.log[:2] == ["check_session", "snapshot"]
    assert dialog._current == "load" and dialog._pages["load"] is not load
    assert dialog._pages["load"].current_choice() == choice
    assert dialog._pages["load"]._projets_error.text() == "Connexion perdue : timeout expired"
    dialog._on_activated()                     # verification toute fraiche : rien
    _run()
    assert dialog.log.count("check_session") == 1


def test_delai_lu_sur_la_classe(home, monkeypatch):  # noqa: F811
    dialog = _logged(home)
    monkeypatch.setattr(type(dialog), "SESSION_CHECK_INTERVAL", 0.0)
    dialog._checked_at -= 0.01
    assert dialog._session_due()


def test_page_occupee_redessin_reporte_puis_rejoue(home):  # noqa: F811
    # Revue : une action de page qui fait tourner processEvents (telechargement
    # de git portable du Check-in) sans dialogue modal -> render() detruisait
    # la page sous son slot.
    dialog = _logged(home, page="checkin")
    page = dialog._pages["checkin"]
    page.setEnabled(False)                     # action de la page en cours

    dialog.schedule_redraw()
    _run()
    assert page.deleted is False and "snapshot" not in dialog.log

    page.setEnabled(True)                      # action finie : la demande est rejouee
    _run()
    assert page.deleted is True and dialog.log.count("snapshot") == 1


def test_curseur_d_attente_redessin_reporte(home, monkeypatch):  # noqa: F811
    from qgis.PyQt import QtWidgets

    dialog = _logged(home)
    monkeypatch.setattr(QtWidgets, "QApplication", type("QApplication", (), {
        "activeModalWidget": staticmethod(lambda: None),
        "activePopupWidget": staticmethod(lambda: None),
        "overrideCursor": staticmethod(lambda: object())}), raising=False)

    dialog.schedule_redraw()
    _run()

    assert "snapshot" not in dialog.log


def test_changement_de_page_apres_une_pause_verifie_avant_de_construire(home):  # noqa: F811
    dialog = _logged(home)
    _pause(dialog)

    dialog._on_row_changed(1)
    _run()

    assert dialog.log[:2] == ["check_session", "list_projects"]
    assert dialog.log.count("list_projects") == 1          # page construite une fois


def test_actualiser_puis_reconnexion_recherche_selection_et_message_gardes(home, monkeypatch):  # noqa: F811
    from constructel_bridge_tests.test_bridge20_home import PROJECTS, _ProjTree

    monkeypatch.setattr(_ProjTree, "setCurrentItem", _ProjTree.select, raising=False)

    projects = PROJECTS + [{"name": "Uccle", "schema": "wyre", "description": "", "updated": ""}]
    dialog = _logged(home, page="projects", projects=projects)

    def check():
        dialog.log.append("check_session")
        dialog.schedule_redraw()               # le plugin vient de se reconnecter
        return True

    dialog.actions = __import__("dataclasses").replace(dialog.actions, check_session=check)
    page = dialog._pages["projects"]
    page._actions = dialog.actions
    page._search.setText("cc")
    page._tree.select(page._entry_items[0])
    assert page._selected()[2] == "Uccle"

    page._feedback.setText("Partage enregistre")
    page._refresh_button.clicked.emit(False)
    assert page._selected()[2] == "Uccle"      # relue, selection gardee
    page._feedback.setText("Liste relue")
    _run()

    fresh = dialog._pages["projects"]
    assert fresh is not page and fresh._feedback.text() == "Liste relue"
    assert fresh._search.text() == "cc"
    assert fresh._selected() is not None and fresh._selected()[2] == "Uccle"


def test_actualiser_en_echec_charger_dit_aussi_la_connexion_perdue(home):  # noqa: F811
    dialog = _logged(home, page="projects", projects=None)
    dialog.show_page("load")
    dialog.show_page("projects")

    def check():
        dialog.log.append("check_session")
        dialog.error.append("Connexion perdue : timeout expired")
        return False

    dialog.actions = __import__("dataclasses").replace(dialog.actions, check_session=check)
    page = dialog._pages["projects"]
    page._actions = dialog.actions
    page._refresh_button.clicked.emit(False)
    _run()

    dialog._on_row_changed(0)
    assert dialog._pages["load"]._projets_error.text() == "Connexion perdue : timeout expired"


def test_jamais_pendant_l_assistant_heberge(home):  # noqa: F811
    from constructel_bridge_tests.test_bridge20_home import _Wizard

    dialog = _logged(home, page="checkin", start_wizard=True, wizard=_Wizard())
    assert dialog._wizard_hosted()
    _pause(dialog)

    dialog._on_activated()
    dialog.schedule_redraw()
    _run()

    assert "check_session" not in dialog.log and "snapshot" not in dialog.log


def test_dialogue_enfant_ouvert_redessin_reporte_a_la_prochaine_activation(home, monkeypatch):  # noqa: F811
    from qgis.PyQt import QtWidgets

    dialog = _logged(home, page="projects")
    page = dialog._pages["projects"]
    child = object()                           # Partager / Enregistrer ouvert par la page
    monkeypatch.setattr(QtWidgets, "QApplication", type("QApplication", (), {
        "activeModalWidget": staticmethod(lambda: child),
        "activePopupWidget": staticmethod(lambda: None)}), raising=False)

    dialog.schedule_redraw()                   # reconnexion pendant le dialogue enfant
    _run()
    assert page.deleted is False and "snapshot" not in dialog.log

    child = dialog                             # dialogue ferme : l'accueil est le modal actif
    dialog._on_activated()
    _run()
    assert page.deleted is True and dialog.log.count("snapshot") == 1
    assert dialog._current == "projects"


def test_menu_ouvert_redessin_reporte(home, monkeypatch):  # noqa: F811
    from qgis.PyQt import QtWidgets

    dialog = _logged(home)
    monkeypatch.setattr(QtWidgets, "QApplication", type("QApplication", (), {
        "activeModalWidget": staticmethod(lambda: None),
        "activePopupWidget": staticmethod(lambda: object())}), raising=False)

    dialog.schedule_redraw()
    _run()

    assert "snapshot" not in dialog.log


def test_redessin_demande_par_le_plugin_differe_et_unique(home):  # noqa: F811
    dialog = _logged(home, page="projects")

    dialog.schedule_redraw()
    dialog.schedule_redraw()
    assert "snapshot" not in dialog.log        # jamais pendant le clic ou la lecture en cours
    _run()

    assert dialog.log.count("snapshot") == 1 and "check_session" not in dialog.log


def test_fenetre_fermee_aucun_redessin_tardif(home):  # noqa: F811
    dialog = _logged(home, page="projects")
    dialog.schedule_redraw()
    dialog.reject()

    _run()

    assert "snapshot" not in dialog.log


def test_reconnexion_pendant_la_verification_un_seul_redessin(home):  # noqa: F811
    dialog = _logged(home, page="projects")

    def check():
        dialog.log.append("check_session")
        dialog.schedule_redraw()               # le plugin vient de se reconnecter
        return True

    dialog.actions = __import__("dataclasses").replace(dialog.actions, check_session=check)
    _pause(dialog)
    dialog._on_activated()
    _run()
    _run()

    assert dialog.log.count("check_session") == 1 and dialog.log.count("snapshot") == 1


# --- page Projets : « Actualiser » et message en direct ------------------------------------------


def test_bouton_actualiser_verifie_puis_relit_les_listes(home):  # noqa: F811
    dialog = _logged(home, page="projects")
    page = dialog._pages["projects"]
    assert page._refresh_button.text() == home.tr("home.projects_refresh")
    assert page._refresh_button.isVisible()

    page._refresh_button.clicked.emit(False)

    assert dialog.log[:2] == ["check_session", "list_projects"]
    assert not dialog._session_due()           # verification comptee par la fenetre


def test_bouton_actualiser_absent_hors_connexion(home):  # noqa: F811
    from constructel_bridge_tests.test_bridge20_home import OFFLINE
    from constructel_bridge_tests.test_bridge20_home_model import snap

    dialog = _logged(home, page="projects", snapshot=snap(**OFFLINE))
    page = dialog._pages["projects"]

    assert not page._refresh_button.isVisible()
    page._on_refresh()
    assert dialog.log == []


def test_actualiser_traduit_en_trois_langues():
    from constructel_bridge.i18n.translations import TRANSLATIONS

    assert [TRANSLATIONS[lang]["home.projects_refresh"] for lang in ("fr", "en", "pt")] == [
        "Actualiser", "Refresh", "Atualizar"]
    assert all(TRANSLATIONS[lang]["home.projects_refresh_tip"] for lang in ("fr", "en", "pt"))


def test_liste_illisible_message_lu_en_direct_pas_dans_l_instantane(home):  # noqa: F811
    dialog = _logged(home, page="projects", projects=None)
    page = dialog._pages["projects"]
    dialog.error.append("Connexion perdue : timeout expired")

    page._on_refresh()

    assert page._message.text() == "Connexion perdue : timeout expired"


def test_charger_rangee_projets_metier_dit_la_connexion_perdue(home):  # noqa: F811
    dialog = _logged(home)
    dialog.error.append("Connexion perdue : timeout expired")

    dialog.render()

    page = dialog._pages["load"]
    assert page._projets_error is not None
    assert page._projets_error.text() == "Connexion perdue : timeout expired"


def test_charger_sans_erreur_aucun_message_de_connexion(home):  # noqa: F811
    dialog = _logged(home)
    dialog.render()
    assert dialog._pages["load"]._projets_error is None


# --- plugin -------------------------------------------------------------------------------------


def test_plugin_reconnexion_impossible_aucun_redessin_demande(bp18, monkeypatch, tmp_path):
    import types

    plugin, _calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path, outcomes=[_refused()])
    plugin._home_dialog = types.SimpleNamespace(schedule_redraw=lambda: pytest.fail("pas de redessin"))
    conns[0].dead = True

    assert plugin._list_qgis_projects() is None


def test_plugin_actions_de_l_accueil_verifient_et_lisent_en_direct(bp18, monkeypatch, tmp_path):
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path, outcomes=[_refused()])
    actions = plugin._home_actions()
    assert actions.connection_error() == ""
    conns[0].dead = True

    assert actions.check_session() is False
    assert len(calls) == 2
    assert actions.connection_error() == plugin._connection_error != ""


def test_pauses_repetees_une_seule_reconnexion_dans_le_delai_de_garde(opened):
    from qgis.PyQt.QtCore import QTimer

    plugin, calls, conns, _cursor, dialog = opened(outcomes=[_refused(), _refused()])
    conns[0].dead = True
    for _ in range(3):
        _pause(dialog)
        _activate(dialog)
        QTimer.run_pending()

    assert len(calls) == 2                     # RECONNECT_RETRY_DELAY respecte


def test_ouverte_hors_connexion_puis_connectee_la_page_projets_est_complete(home, bp18, monkeypatch, tmp_path):  # noqa: F811
    # Deconnexion : fenetre ouverte hors connexion, « Se connecter » dans la
    # fenetre -> la page Projets doit etre la page 2.1 (Mes projets, Partages,
    # Publies), pas la page 2.0 faute d'actions projets QGIS.
    from constructel_bridge import bridge_home_projects as hp
    from constructel_bridge_tests.test_bridge18_connect import _make_plugin
    from constructel_bridge_tests.test_bridge23_reconnect import _psycopg2, _ReconnectCursor

    cursor = _ReconnectCursor()
    plugin, *_ = _make_plugin(bp18, monkeypatch, tmp_path, [None], cursor=cursor, stored_ad_pw="ad-pw")
    _psycopg2(monkeypatch, [None], cursor)
    plugin._home_plugin_summary = lambda: None
    plugin._home_checkin_state = lambda _summary: None
    plugin._ui_ready = True
    assert not plugin._connected
    actions = plugin._home_actions()
    actions = __import__("dataclasses").replace(actions, connect=plugin._auto_connect)
    dialog = home.HomeDialog(actions, None, page="projects")
    plugin._home_dialog = dialog
    assert dialog._pages["projects"]._mode == hp.MODE_OFFLINE

    dialog._on_connect()

    assert plugin._connected
    page = dialog._pages["projects"]
    assert page._mode == hp.MODE_QGIS
    assert "Mon projet" in _names(page)


def test_redessin_reporte_un_seul_nouvel_essai_programme(home):  # noqa: F811
    from qgis.PyQt.QtCore import QTimer

    dialog = _logged(home, page="checkin")
    dialog._pages["checkin"].setEnabled(False)
    for _ in range(3):
        dialog.schedule_redraw()
    for _ in range(4):
        _run()

    assert len(QTimer._pending) == 1           # jamais une chaine de rappels par demande
