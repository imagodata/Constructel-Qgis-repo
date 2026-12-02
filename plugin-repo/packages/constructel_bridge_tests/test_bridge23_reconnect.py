"""Bridge 2.3 : reconnexion apres veille, verrouillage ou pause longue.

Symptome de production : apres une veille (ou une pause sans veille), la page
Projets n'affiche plus rien (rubrique « Commun », projets QGIS en base, projets
metier a l'etape Perimetre de Charger) jusqu'au redemarrage de QGIS. Cause :
UNE connexion psycopg2 ouverte a la connexion et jamais rouverte ; un socket
mort cote reseau garde ``closed == 0``, la premiere requete leve
OperationalError, l'erreur est avalee et la liste rendue vide.

Doublures seulement (faux psycopg2, jamais de base reelle).
"""
from __future__ import annotations

import sys
import types

import pytest

from constructel_bridge import bridge_nominatif as bn
from constructel_bridge import bridge_projets as pj
from constructel_bridge import bridge_qgis_store as qgis_store
from constructel_bridge_tests.test_bridge18_connect import LOGIN, _ldap_failed, _PgErr, _make_plugin, _refused
from constructel_bridge_tests.test_bridge18_layers import pi  # noqa: F401  (fixture)
from constructel_bridge_tests.test_bridge21_plugin_projets import _ProjetCursor, _snapshot

KEEPALIVE = {"keepalives": 1, "keepalives_idle": 60, "keepalives_interval": 10, "keepalives_count": 6}
LOST = "server closed the connection unexpectedly\n\tThis probably means the server terminated abnormally"
VISIBLE_ROW = ("Mon projet", LOGIN, None, None, None, False, False, "OWNER",
               3, None, LOGIN, True, True, 0, "")


class OperationalError(_PgErr):
    pass


class InterfaceError(_PgErr):
    pass


class _ReconnectCursor(_ProjetCursor):
    """Curseur 2.1 (capacites, registre) + projets QGIS visibles et projets de
    reference (rubrique « Commun » = schema public)."""

    description = [("name",), ("description",), ("updated",), ("schema",)]

    def execute(self, sql, params=None):
        if sql == qgis_store.VISIBLE_QUERY:
            self.executed.append((sql, params))
            self._one, self._all = None, [VISIBLE_ROW]
            return
        if "information_schema.tables" in sql:
            self.executed.append((sql, params))
            self._one, self._all = (params[0] == "public",), []
            return
        if "qgis_projects" in sql and "SELECT name" in sql:
            self.executed.append((sql, params))
            self._one, self._all = None, [("plan_commun", "", "", params[0])]
            return
        super().execute(sql, params)


class _DeadCursor:
    def execute(self, sql, params=None):
        raise OperationalError(LOST)

    def close(self):
        pass


class _Conn:
    """Connexion psycopg2 factice. ``dead`` : socket mort cote reseau, que
    psycopg2 ne voit pas (``closed`` reste 0) ; chaque requete leve
    OperationalError. ``closed`` non nul : cursor() leve InterfaceError."""

    def __init__(self, cursor, dead=False):
        self._cursor = cursor
        self.dead = dead
        self.closed = 0
        self.autocommit = False

    def cursor(self):
        if self.closed:
            raise InterfaceError("connection already closed")
        return _DeadCursor() if self.dead else self._cursor

    def close(self):
        self.closed = 1


def _psycopg2(monkeypatch, outcomes, cursor):
    """outcomes[i] : None (connexion saine), "dead" (connexion qui meurt a la
    premiere requete) ou une Exception levee par le i-eme connect()."""
    calls, conns = [], []
    module = types.ModuleType("psycopg2")
    module.Error = _PgErr
    module.OperationalError = OperationalError
    module.InterfaceError = InterfaceError

    def connect(**kwargs):
        calls.append(kwargs)
        idx = len(calls) - 1
        outcome = outcomes[idx] if idx < len(outcomes) else None
        if isinstance(outcome, Exception):
            raise outcome
        conn = _Conn(cursor, dead=outcome == "dead")
        conns.append(conn)
        return conn

    module.connect = connect
    monkeypatch.setitem(sys.modules, "psycopg2", module)
    return calls, conns


def _nominal(bp18, monkeypatch, tmp_path, outcomes=()):
    cursor = _ReconnectCursor()
    plugin, *_ = _make_plugin(bp18, monkeypatch, tmp_path, [None], cursor=cursor, stored_ad_pw="ad-pw")
    calls, conns = _psycopg2(monkeypatch, [None, *outcomes], cursor)
    plugin._auto_connect()
    plugin._ui_ready = True                    # action de la personne : interface prete
    assert plugin._connected and plugin._auth_mode == bn.AUTH_MODE_NOMINAL
    return plugin, calls, conns, cursor


def _shared(bp18, monkeypatch, tmp_path, outcomes=()):
    cursor = _ReconnectCursor()
    plugin, *_ = _make_plugin(bp18, monkeypatch, tmp_path, [None], cursor=cursor)
    calls, conns = _psycopg2(monkeypatch, [None, *outcomes], cursor)
    assert plugin._connect_shared(silent=True)
    plugin._ui_ready = True
    assert plugin._auth_mode == bn.AUTH_MODE_SHARED
    return plugin, calls, conns, cursor


def _criticals(plugin):
    bar = plugin.iface.messageBar()
    return [m for (k, _t, m) in bar.messages if k == "critical"] + [i.text for i in bar.items]


# --- reproduction du bug : socket mort, closed == 0 --------------------------------------


def test_socket_mort_projets_qgis_reconnecte_et_rejoue_la_lecture(bp18, monkeypatch, tmp_path):
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path)
    conns[0].dead = True                       # veille : closed reste 0

    rows = plugin._list_qgis_projects()

    assert rows is not None and [r.name for r in rows] == ["Mon projet"]
    assert len(calls) == 2
    assert plugin._conn is conns[1]


def test_socket_mort_rubrique_commun_reconnecte_et_rejoue_la_lecture(bp18, monkeypatch, tmp_path):
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path)
    conns[0].dead = True

    projects = plugin._list_db_projects()

    assert projects == [{"name": "plan_commun", "description": "", "updated": "", "schema": "public"}]
    assert len(calls) == 2


def test_connexion_marquee_fermee_par_psycopg2_est_rouverte(bp18, monkeypatch, tmp_path):
    # Apres une premiere erreur, psycopg2 passe closed a 2 : les gardes
    # « if self._conn.closed » rendaient ensuite None pour toujours.
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path)
    conns[0].closed = 2

    rows = plugin._list_qgis_projects()

    assert rows is not None and len(calls) == 2


def test_reconnexion_reprend_les_memes_parametres_nominatifs(bp18, monkeypatch, tmp_path):
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path)
    conns[0].dead = True

    plugin._list_qgis_projects()

    first, second = calls
    for key in ("host", "port", "dbname", "user", "password", "sslmode", "sslrootcert", "options"):
        assert second[key] == first[key], key
    assert second["user"] == LOGIN and second["password"] == "ad-pw"
    assert second["connect_timeout"] == bp18.NOMINAL_CONNECT_TIMEOUT
    assert plugin._auth_mode == bn.AUTH_MODE_NOMINAL and plugin._pg_login == LOGIN


def test_reconnexion_relit_operateurs_perimetre_et_registre(bp18, monkeypatch, tmp_path):
    from constructel_bridge import bridge_operators as bo

    plugin, _calls, conns, cur = _nominal(bp18, monkeypatch, tmp_path)
    plugin._projets = ()                       # registre perdu (liste vide a l'ecran)
    conns[0].dead = True

    plugin._list_qgis_projects()

    sql = cur.sql()
    assert sql.count(bo.OPERATORS_QUERY) == 2
    assert sql.count(pj.CAPABILITIES_QUERY) == 2 and sql.count(pj.PROJETS_QUERY) == 2
    assert [p.code for p in plugin._projets] == ["GOFIBER"]


def test_reconnexion_partagee_repose_app_current_user_et_borne_le_delai(bp18, monkeypatch, tmp_path):
    plugin, calls, conns, cur = _shared(bp18, monkeypatch, tmp_path)
    before = sum("app.current_user" in s for s in cur.sql())
    conns[0].dead = True

    assert plugin._list_db_projects() is not None

    assert len(calls) == 2
    assert calls[1]["user"] == calls[0]["user"] == "ftth_editor"
    assert calls[1]["password"] == calls[0]["password"]
    assert calls[1]["connect_timeout"] == bp18.NOMINAL_CONNECT_TIMEOUT
    assert sum("app.current_user" in s for s in cur.sql()) == before + 1
    assert plugin._auth_mode == bn.AUTH_MODE_SHARED


# --- keepalive TCP ------------------------------------------------------------------------


def test_keepalive_tcp_demande_en_nominatif(bp18, monkeypatch, tmp_path):
    _plugin, calls, _conns, _cur = _nominal(bp18, monkeypatch, tmp_path)
    assert {k: calls[0].get(k) for k in KEEPALIVE} == KEEPALIVE


def test_keepalive_tcp_demande_en_partage(bp18, monkeypatch, tmp_path):
    _plugin, calls, _conns, _cur = _shared(bp18, monkeypatch, tmp_path)
    assert {k: calls[0].get(k) for k in KEEPALIVE} == KEEPALIVE


def test_keepalive_tcp_sur_la_connexion_des_styles(pi, monkeypatch):  # noqa: F811
    calls = []
    module = types.ModuleType("psycopg2")
    module.Error = Exception

    def connect(**kwargs):
        calls.append(kwargs)
        raise Exception("stop here")

    module.connect = connect
    monkeypatch.setitem(sys.modules, "psycopg2", module)
    pi._apply_styles_from_db({"host": "h", "user": LOGIN}, "pw", {})
    assert {k: calls[0].get(k) for k in KEEPALIVE} == KEEPALIVE


# --- echec de la reconnexion : message, pas de liste vide silencieuse ---------------------


def test_reconnexion_impossible_message_traduit_et_liste_illisible(bp18, monkeypatch, tmp_path, pi):  # noqa: F811
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path, outcomes=[_refused()])
    conns[0].dead = True

    assert plugin._list_qgis_projects() is None          # « illisible », jamais []
    assert plugin._list_db_projects() is None

    expected_start = bp18.tr("conn.lost_failed", error="§").split("§")[0]
    assert any(m.startswith(expected_start) for m in _criticals(plugin))
    assert _snapshot(plugin).connection_error.startswith(expected_start)
    assert len(calls) == 2                              # une seule tentative, pas de boucle


def test_reconnexion_impossible_garde_la_session_et_ne_retente_pas_aussitot(bp18, monkeypatch, tmp_path):
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path, outcomes=[_refused()])
    conns[0].dead = True

    for _ in range(3):
        plugin._list_qgis_projects()

    assert len(calls) == 2
    assert plugin._connected is True and plugin._pg_login == LOGIN
    # le mot de passe n'est pas oublie sur un echec reseau
    assert plugin._stored_ad_password(LOGIN) == "ad-pw"


def test_reconnexion_reussie_efface_le_message_d_echec(bp18, monkeypatch, tmp_path):
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path, outcomes=[_refused(), None])
    conns[0].dead = True
    plugin._list_qgis_projects()
    assert plugin._connection_error

    plugin._reconnect_retry_after = 0                  # delai de garde ecoule
    assert plugin._list_qgis_projects() is not None
    assert plugin._connection_error == ""
    assert plugin._error_item is None


def test_pas_de_reconnexion_recursive(bp18, monkeypatch, tmp_path):
    # La nouvelle connexion meurt aussi a sa premiere requete (relecture des
    # registres pendant la reconnexion) : aucune reconnexion imbriquee.
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path, outcomes=["dead"])
    conns[0].dead = True

    result = plugin._list_qgis_projects()

    assert len(calls) == 2
    assert result is None
    assert plugin._connection_error and plugin._reconnecting is False


def test_erreur_sql_ordinaire_ne_declenche_pas_de_reconnexion(bp18, monkeypatch, tmp_path):
    plugin, calls, _conns, cur = _nominal(bp18, monkeypatch, tmp_path)

    def denied(sql, params=None):
        raise _PgErr("permission denied for function fn_qgis_projects_visible")

    monkeypatch.setattr(cur, "execute", denied)
    assert plugin._list_qgis_projects() is None
    assert len(calls) == 1


# --- ouverture de l'accueil : la connexion est verifiee avant l'instantane ------------------


def test_ouverture_accueil_reconnecte_avant_l_instantane(bp18, monkeypatch, tmp_path):
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path)
    plugin._projets = ()
    conns[0].dead = True

    assert plugin._ensure_live_session() is True

    assert len(calls) == 2 and [p.code for p in plugin._projets] == ["GOFIBER"]


def test_ouverture_accueil_connexion_saine_aucune_reconnexion(bp18, monkeypatch, tmp_path):
    plugin, calls, _conns, _cur = _nominal(bp18, monkeypatch, tmp_path)
    assert plugin._ensure_live_session() is True
    assert len(calls) == 1


def test_classification_des_erreurs_de_connexion():
    from constructel_bridge.bridge_db_session import is_connection_lost

    class QueryCanceledError(OperationalError):
        pass

    def with_code(cls, code):
        exc = cls("x")
        exc.pgcode = code
        return exc

    assert is_connection_lost(OperationalError(LOST))
    assert is_connection_lost(InterfaceError("connection already closed"))
    assert is_connection_lost(with_code(OperationalError, "57P01"))     # admin_shutdown
    assert is_connection_lost(with_code(OperationalError, "08006"))
    assert not is_connection_lost(with_code(OperationalError, "55P03"))  # lock_not_available
    assert not is_connection_lost(QueryCanceledError("canceling statement due to statement timeout"))
    assert not is_connection_lost(_PgErr("permission denied"))
    assert not is_connection_lost(RuntimeError("boom"))
    closed = types.SimpleNamespace(closed=2)
    assert is_connection_lost(RuntimeError("boom"), closed)


def test_reconnexion_fenetre_ouverte_jamais_de_render_direct(bp18, monkeypatch, tmp_path):
    # Revue 2.3 : un render() differe partait dans la boucle d'un dialogue
    # enfant (Partager, Enregistrer) et detruisait la page sous lui. 2.3.1 :
    # le plugin ne fait que DEMANDER un redessin (schedule_redraw) ; la
    # fenetre l'applique a un moment sur (aucun dialogue enfant ouvert,
    # test_bridge231_home_refresh).
    from qgis.PyQt.QtCore import QTimer

    plugin, _calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path)
    asked = []
    plugin._home_dialog = types.SimpleNamespace(render=lambda: pytest.fail("redessin pendant une action"),
                                                schedule_redraw=lambda: asked.append(1))
    conns[0].dead = True
    QTimer._pending = []

    assert plugin._list_qgis_projects() is not None
    QTimer.run_pending()
    assert asked == [1]


def test_ouverture_de_l_accueil_verifie_la_connexion(bp18, monkeypatch, tmp_path):
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path)
    conns[0].dead = True
    seen = []

    class _Home:
        def __init__(self, actions, *args, **kwargs):
            seen.append(actions.snapshot is not None and len(calls))

        def exec(self):
            return 0

    fake = types.ModuleType("constructel_bridge.bridge_home")
    fake.HomeDialog = _Home
    monkeypatch.setitem(sys.modules, "constructel_bridge.bridge_home", fake)
    monkeypatch.setattr(bp18, "_delete_dialog", lambda dialog: None)

    plugin._on_home("projects")

    assert seen == [2]                         # reconnecte AVANT la construction de la fenetre


# --- revue : refus du mot de passe, garde, etat degrade, effets de _connect --------------------


def test_mot_de_passe_refuse_a_la_reconnexion_n_est_plus_jamais_rejoue(bp18, monkeypatch, tmp_path):
    # I10 : un mot de passe AD change pendant la nuit -> UN bind refuse, puis
    # plus aucune tentative automatique (verrouillage du compte AD).
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path, outcomes=[_ldap_failed()])
    conns[0].dead = True

    plugin._list_qgis_projects()
    plugin._reconnect_retry_after = 0                  # meme apres le delai de garde
    plugin._list_qgis_projects()
    plugin._list_db_projects()

    assert len(calls) == 2
    assert plugin._stored_ad_password(LOGIN) == "" and not plugin._ad_password
    assert plugin._connection_error


def test_connexion_manuelle_reussie_leve_le_blocage_et_le_message(bp18, monkeypatch, tmp_path):
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path, outcomes=[_ldap_failed()])
    conns[0].dead = True
    plugin._list_qgis_projects()
    assert plugin._connection_error

    assert plugin._connect("new-pw", silent=True, login=LOGIN)       # « Se connecter »

    assert plugin._connection_error == "" and plugin._error_item is None
    conns[-1].dead = True
    assert plugin._list_qgis_projects() is not None                  # reconnexion de nouveau permise
    assert calls[-1]["password"] == "new-pw"


def test_nouvelle_perte_juste_apres_la_reconnexion_pose_le_delai_de_garde(bp18, monkeypatch, tmp_path):
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path, outcomes=["dead", "dead", "dead"])
    conns[0].dead = True

    for _ in range(3):
        plugin._list_db_projects()

    assert len(calls) == 2                              # une reconnexion, pas une par lecture


def test_connexion_marquee_fermee_puis_nouvelle_perte_une_seule_reconnexion(bp18, monkeypatch, tmp_path):
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path, outcomes=["dead", "dead"])
    conns[0].closed = 2

    assert plugin._list_qgis_projects() is None
    assert len(calls) == 2


def test_reconnexion_degradee_garde_registres_perimetre_et_message(bp18, monkeypatch, tmp_path):
    # La nouvelle connexion meurt pendant la relecture des registres : ce
    # n'est pas un succes -- etat de la session conserve, message affiche.
    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path, outcomes=["dead"])
    caps, projets, scope = plugin._projet_caps, plugin._projets, plugin._scope
    operators = list(plugin._operators)
    successes = plugin.iface.messageBar().kinds().count("success")
    conns[0].dead = True

    assert plugin._list_qgis_projects() is None

    assert plugin._projet_caps == caps and plugin._projets == projets and plugin._scope == scope
    assert list(plugin._operators) == operators and plugin._operators_unavailable is False
    assert plugin._connection_error
    assert plugin.iface.messageBar().kinds().count("success") == successes


def test_reconnexion_sans_message_de_succes_ni_avertissement_repete(bp18, monkeypatch, tmp_path):
    plugin, _calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path)
    bar = plugin.iface.messageBar()
    before = (list(bar.messages), list(bar.items))
    conns[0].dead = True

    plugin._list_qgis_projects()

    assert (bar.messages, bar.items) == before


def test_reconnexion_ne_relance_pas_l_assistant_du_premier_setup(bp18, monkeypatch, tmp_path):
    from qgis.core import QgsSettings

    plugin, _calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path)
    QgsSettings().setValue("constructel_bridge/onboarding_done", False)
    opened = []
    monkeypatch.setattr(plugin, "_open_first_setup", lambda is_new: opened.append(is_new))
    conns[0].dead = True

    plugin._list_qgis_projects()

    assert opened == [] and plugin._pending_onboarding is None


def test_ouverture_projet_reconnexion_impossible_message_sans_exception(bp18, monkeypatch, tmp_path):
    from qgis.core import QgsProject
    from qgis.PyQt.QtWidgets import QMessageBox

    plugin, calls, conns, _cur = _nominal(bp18, monkeypatch, tmp_path, outcomes=[_refused()])
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: shown.append(a[2])), raising=False)
    conns[0].closed = 2                                 # psycopg2 : cursor() leverait InterfaceError

    assert plugin._read_and_clean_project(QgsProject.instance(), "wyre", "x") is False

    expected_start = bp18.tr("conn.lost_failed", error="§").split("§")[0]
    assert shown and shown[-1].startswith(expected_start)
