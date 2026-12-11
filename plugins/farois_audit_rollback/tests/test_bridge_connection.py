"""Identity isolation when history is opened from a portable Bridge project."""

import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest

from plugins.farois_audit_rollback.db import bridge_connection
from plugins.farois_audit_rollback.db.errors import AuditRepositoryError
from plugins.farois_audit_rollback.db.qgis_connection import (
    repository_context_key,
    repository_for_layer,
)


@pytest.fixture
def bridge_source(monkeypatch):
    monkeypatch.setattr(bridge_connection, "_BRIDGE_ENDPOINTS", set())
    module = ModuleType("constructel_bridge.bridge_plugin")
    module.DEFAULT_HOST, module.DEFAULT_PORT, module.DEFAULT_DBNAME = (
        "db.example",
        5432,
        "farois_ftth",
    )
    Bridge = type("Bridge", (), {"__module__": module.__name__})
    bridge = Bridge()
    bridge._connected, bridge._auth_mode, bridge._pg_login = True, "nominal", "user_b"
    bridge._ad_password, bridge._password = "nominal-secret", "shared-secret"
    params = {
        "host": "db.example",
        "port": "5432",
        "dbname": "farois_ftth",
        "user": "user_b",
        "sslmode": "verify-full",
        "sslrootcert": "/bridge/ca.pem",
        "sslcert": "/bridge/client.pem",
        "sslkey": "/bridge/client.key",
        "options": "-c search_path=wyre,public",
        "keepalives": "1",
    }
    bridge._conn = Mock(closed=0)
    bridge._conn.get_dsn_parameters.return_value = params
    utils = ModuleType("qgis.utils")
    utils.plugins = {"constructel_bridge": bridge}
    uri = SimpleNamespace(
        host=lambda: "db.example",
        port=lambda: "5432",
        database=lambda: "farois_ftth",
        schema=lambda: "wyre",
        table=lambda: "structures",
        username=lambda: "previous_user_a",
        connectionInfo=Mock(return_value="service=standalone"),
    )
    core = ModuleType("qgis.core")
    core.QgsDataSourceUri = lambda source: uri
    driver = ModuleType("psycopg2")
    owned = Mock(closed=0)
    owned.cursor.return_value.fetchall.return_value = [("id",)]
    owned.cursor.return_value.fetchone.return_value = (False,)
    driver.connect = Mock(return_value=owned)
    for name, value in {
        "qgis": ModuleType("qgis"),
        "qgis.core": core,
        "qgis.utils": utils,
        module.__name__: module,
        "psycopg2": driver,
    }.items():
        monkeypatch.setitem(sys.modules, name, value)
    layer = SimpleNamespace(
        id=lambda: "layer", source=lambda: "portable-project-source"
    )
    return SimpleNamespace(
        bridge=bridge,
        uri=uri,
        driver=driver,
        owned=owned,
        layer=layer,
        params=params,
        utils=utils,
    )


def test_bridge_current_login_wins_over_shared_project_previous_user(bridge_source):
    f = bridge_source
    repo = repository_for_layer(f.layer)
    kwargs = f.driver.connect.call_args.kwargs
    assert kwargs["user"] == "user_b" and kwargs["password"] == "nominal-secret"
    assert kwargs["sslmode"] == "verify-full"
    assert kwargs["sslrootcert"] == "/bridge/ca.pem"
    assert (
        kwargs["sslcert"] == "/bridge/client.pem"
        and kwargs["sslkey"] == "/bridge/client.key"
    )
    assert kwargs["keepalives"] == "1" and kwargs["connect_timeout"] == 5
    assert kwargs["application_name"].startswith("QGIS")
    f.uri.connectionInfo.assert_not_called()  # no stale authcfg expansion
    assert "Bridge" in repo.connection_label
    repo.close()
    f.owned.close.assert_called_once()
    f.bridge._conn.close.assert_not_called()
    f.bridge._conn.commit.assert_not_called()
    f.bridge._conn.rollback.assert_not_called()


def test_shared_project_does_not_reuse_creator_certificate_paths(bridge_source):
    f = bridge_source
    stale = {
        "sslcert": "C:/Users/Simon/certificates/personal.crt",
        "sslkey": "C:/Users/Simon/certificates/personal.key",
        "sslrootcert": "C:/Users/Simon/certificates/root.crt",
        "passfile": "C:/Users/Simon/AppData/pgpass.conf",
    }
    f.uri.hasParam = lambda key: key in stale
    f.uri.param = Mock(side_effect=lambda key: stale[key])
    repository_for_layer(f.layer)
    kwargs = f.driver.connect.call_args.kwargs
    assert (
        kwargs["sslcert"] == "/bridge/client.pem"
        and kwargs["sslkey"] == "/bridge/client.key"
    )
    assert kwargs["sslrootcert"] == "/bridge/ca.pem" and "passfile" not in kwargs
    assert all(value not in kwargs.values() for value in stale.values())
    f.uri.param.assert_not_called()
    f.uri.connectionInfo.assert_not_called()


@pytest.mark.parametrize(
    "field,value", [("host", "elsewhere"), ("port", "5433"), ("database", "other_db")]
)
def test_different_endpoint_keeps_its_own_credentials(bridge_source, field, value):
    f = bridge_source
    setattr(f.uri, field, lambda: value)
    repo = repository_for_layer(f.layer)
    f.driver.connect.assert_called_once_with("service=standalone", connect_timeout=5)
    assert "Bridge" not in repo.connection_label


def test_service_only_connection_is_left_to_qgis(bridge_source):
    f = bridge_source
    f.uri.host = lambda: ""
    repository_for_layer(f.layer)
    f.driver.connect.assert_called_once_with("service=standalone", connect_timeout=5)


def test_shared_bridge_session_uses_its_own_password(bridge_source):
    f = bridge_source
    f.bridge._auth_mode, f.bridge._pg_login = "shared", ""
    f.params["user"] = "ftth_editor"
    repository_for_layer(f.layer)
    assert f.driver.connect.call_args.kwargs["password"] == "shared-secret"


@pytest.mark.parametrize(
    "change",
    ["disconnected", "closed", "missing_password", "identity_mismatch", "unknown_mode"],
)
def test_broken_matching_bridge_never_falls_back_to_layer(bridge_source, change):
    f = bridge_source
    if change == "disconnected":
        f.bridge._connected = False
        f.bridge._conn = None
    elif change == "closed":
        f.bridge._conn.closed = 2
    elif change == "missing_password":
        f.bridge._ad_password = None
    elif change == "identity_mismatch":
        f.bridge._pg_login = "different_user"
    else:
        f.bridge._auth_mode = "unknown"
    with pytest.raises(AuditRepositoryError):
        repository_for_layer(f.layer)
    f.driver.connect.assert_not_called()
    f.uri.connectionInfo.assert_not_called()


def test_connection_error_does_not_expose_driver_dsn_or_fallback(bridge_source):
    f = bridge_source
    f.driver.connect.side_effect = RuntimeError(
        "password=nominal-secret sslkey=/bridge/client.key"
    )
    with pytest.raises(AuditRepositoryError) as error:
        repository_for_layer(f.layer)
    assert "nominal-secret" not in str(error.value) and "client.key" not in str(
        error.value
    )
    assert error.value.__suppress_context__
    assert f.driver.connect.call_count == 1
    f.uri.connectionInfo.assert_not_called()


@pytest.mark.parametrize(
    "change", ["new_connection", "disconnected", "closed", "unloaded", "new_plugin"]
)
def test_old_identity_is_closed_before_history_or_undo(bridge_source, change):
    f = bridge_source
    repo = repository_for_layer(f.layer)
    repo.engine_available = True
    f.owned.reset_mock()
    if change == "new_connection":
        f.bridge._conn = Mock(closed=0)
        f.bridge._conn.get_dsn_parameters.return_value = dict(f.params, user="user_c")
        f.bridge._pg_login = "user_c"
    elif change == "disconnected":
        f.bridge._connected = False
    elif change == "closed":
        f.bridge._conn.closed = 2
    elif change == "unloaded":
        f.utils.plugins.clear()
    else:
        f.utils.plugins["constructel_bridge"] = SimpleNamespace(
            _connected=True,
            _auth_mode="nominal",
            _pg_login="user_b",
            _conn=f.bridge._conn,
        )
    with pytest.raises(AuditRepositoryError):
        repo.layer_history("wyre", "structures")
    with pytest.raises(AuditRepositoryError):
        repo.revert_change("change", "reason")
    f.owned.cursor.assert_not_called()
    f.owned.commit.assert_not_called()
    assert f.owned.close.called


def test_repository_cache_key_changes_on_bridge_reconnection(bridge_source):
    f = bridge_source
    old_key = repository_context_key(f.layer)
    f.bridge._conn = Mock(closed=0)
    f.bridge._conn.get_dsn_parameters.return_value = f.params
    assert repository_context_key(f.layer) != old_key


def test_unloading_bridge_does_not_allow_reopening_old_project_credentials(
    bridge_source,
):
    f = bridge_source
    repository_for_layer(f.layer)
    f.driver.connect.reset_mock()
    f.utils.plugins.clear()
    for _ in range(2):
        with pytest.raises(AuditRepositoryError, match="Bridge"):
            repository_for_layer(f.layer)
    f.driver.connect.assert_not_called()
    f.uri.connectionInfo.assert_not_called()


def test_standalone_repository_is_invalidated_when_bridge_becomes_active(bridge_source):
    f = bridge_source
    f.utils.plugins.clear()
    repo = repository_for_layer(f.layer)
    f.owned.reset_mock()
    f.utils.plugins["constructel_bridge"] = f.bridge
    with pytest.raises(AuditRepositoryError, match="changé"):
        repo.layer_history("wyre", "structures")
    f.owned.cursor.assert_not_called()


def test_worker_uses_captured_bridge_login_without_qgis_access(bridge_source, monkeypatch):
    from plugins.farois_audit_rollback.db.qgis_connection import (
        capture_connection_context, repository_from_connection_context,
    )
    f = bridge_source
    context = capture_connection_context(f.layer)
    assert "nominal-secret" not in repr(context) and "user_b" not in repr(context)
    monkeypatch.delitem(sys.modules, "qgis.core")
    monkeypatch.delitem(sys.modules, "qgis.utils")
    repository = repository_from_connection_context(context)
    assert f.driver.connect.call_args.kwargs["user"] == "user_b"
    assert repository._session_guard is None
    repository.close()


def test_worker_repository_rejects_new_session_before_becoming_usable(bridge_source):
    from plugins.farois_audit_rollback.db.qgis_connection import (
        bind_repository_session, capture_connection_context, repository_from_connection_context,
    )
    f = bridge_source
    context = capture_connection_context(f.layer)
    repository = repository_from_connection_context(context)
    f.owned.reset_mock()
    f.bridge._connected = False
    with pytest.raises(AuditRepositoryError, match="Bridge"):
        bind_repository_session(repository, f.layer, context.bridge_token)
    f.owned.close.assert_called_once()
    f.owned.cursor.assert_not_called()
