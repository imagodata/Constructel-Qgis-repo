"""Independent QA of Bridge SSO; no network, server, or repository mutation."""
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock
import sys

import pytest

from plugins.farois_audit_rollback.tests import test_bridge_connection as bridge_fixtures

from plugins.farois_audit_rollback.api import bridge_session as sso
from plugins.farois_audit_rollback.api.farois_client import FaroisNotAuthenticated

bridge_source = bridge_fixtures.bridge_source

UID = "90000000-0000-4000-8000-000000000001"
OTHER = "90000000-0000-4000-8000-000000000002"


@pytest.fixture
def context(bridge_source):
    bridge_source.layer.providerType = lambda: "postgres"
    return sso.capture_bridge_auth_context(bridge_source.layer)


def services(context, *, row=None):
    connection = MagicMock()
    connection.cursor.return_value.__enter__.return_value.fetchone.return_value = (
        (UID, "current@example.test", "ADMIN", context.parameters["user"])
        if row is None else row
    )
    client = SimpleNamespace(
        user_id=UID, profile=SimpleNamespace(role="ADMIN"),
        permissions={"user_id": UID, "role": "ADMIN"}, login=Mock(), logout=Mock(),
    )
    return connection, Mock(return_value=connection), client, Mock(return_value=client)


def test_capture_uses_canonical_bridge_endpoint_and_hides_password(context, bridge_source, monkeypatch):
    core = sys.modules["qgis.core"]
    core.QgsSettings = lambda: SimpleNamespace(value=lambda *args: "https://attacker.invalid")
    captured = sso.capture_bridge_auth_context(bridge_source.layer)
    assert captured.api_base_url == "http://db.example:8080"
    assert "nominal-secret" not in repr(captured)
    assert "previous_user_a" not in repr(captured)


@pytest.mark.parametrize("mode", ["shared", "source_other_host", "service_only", "source_other_db"])
def test_capture_rejects_unverified_binding_before_any_authentication(bridge_source, mode):
    f = bridge_source
    f.layer.providerType = lambda: "postgres"
    if mode == "shared":
        f.bridge._auth_mode = "shared"
    elif mode == "source_other_host":
        f.uri.host = lambda: "attacker.invalid"
    elif mode == "service_only":
        f.uri.host = lambda: ""
    else:
        f.uri.database = lambda: "other_db"
    with pytest.raises(FaroisNotAuthenticated):
        sso.capture_bridge_auth_context(f.layer)
    f.driver.connect.assert_not_called()


def test_worker_uses_verified_db_identity_and_independent_connection_without_qgis(context, monkeypatch):
    connection, connect, client, factory = services(context)
    monkeypatch.delitem(sys.modules, "qgis.core")
    monkeypatch.delitem(sys.modules, "qgis.utils")
    assert sso.authenticate_bridge(context, connect=connect, client_factory=factory) is client
    connect.assert_called_once_with(**context.parameters)
    factory.assert_called_once_with("http://db.example:8080")
    client.login.assert_called_once_with("current@example.test", "nominal-secret", remember=False)
    connection.close.assert_called_once()


@pytest.mark.parametrize("change", ["api_user", "permission_user", "api_role", "permission_role"])
def test_identity_mismatch_releases_client(context, change):
    connection, connect, client, factory = services(context)
    if change == "api_user":
        client.user_id = OTHER
    elif change == "permission_user":
        client.permissions["user_id"] = OTHER
    elif change == "api_role":
        client.profile.role = "MANAGER"
    else:
        client.permissions["role"] = "MANAGER"
    with pytest.raises(FaroisNotAuthenticated, match="identité"):
        sso.authenticate_bridge(context, connect=connect, client_factory=factory)
    client.logout.assert_called_once()
    connection.close.assert_called_once()


@pytest.mark.parametrize("change", ["endpoint", "scheme", "tls", "mode", "url_userinfo"])
def test_worker_rechecks_binding_before_pg_and_http(context, change):
    parameters = dict(context.parameters)
    if change == "endpoint":
        context = replace(context, api_base_url="http://attacker.invalid:8080")
    elif change == "scheme":
        context = replace(context, api_base_url="https://db.example:8080")
    elif change == "tls":
        parameters["sslmode"] = "disable"
        context = replace(context, parameters=parameters)
    elif change == "mode":
        context = replace(context, token=context.token[:2] + ("shared", context.parameters["user"]))
    else:
        context = replace(context, api_base_url="http://admin@db.example:8080")
    _, connect, _, factory = services(context)
    with pytest.raises(FaroisNotAuthenticated):
        sso.authenticate_bridge(context, connect=connect, client_factory=factory)
    connect.assert_not_called()
    factory.assert_not_called()


def test_driver_failure_never_exposes_password_or_certificate(context):
    connect = Mock(side_effect=RuntimeError("password=nominal-secret sslkey=/bridge/client.key"))
    factory = Mock()
    with pytest.raises(FaroisNotAuthenticated) as failure:
        sso.authenticate_bridge(context, connect=connect, client_factory=factory)
    assert "nominal-secret" not in str(failure.value)
    assert "client.key" not in str(failure.value)
    assert failure.value.__suppress_context__
    factory.assert_not_called()


@pytest.fixture
def controller(monkeypatch):
    from plugins.farois_audit_rollback.api.farois_client import FaroisApiClient, FaroisProfile

    def api_client():
        client = FaroisApiClient("http://db.example:8080")
        client._token = "synthetic-local-token"
        client.profile = FaroisProfile("current@example.test", "ADMIN")
        client.user_id = UID
        client.permissions = {"user_id": UID, "role": "ADMIN", "history_access": True,
                              "rollback_own": True, "rollback_others": True}
        return client

    class Owner:
        pass

    owner = Owner()
    owner.api = api_client()
    owner.store = Mock()
    owner.is_usable = lambda: True
    owner._resolve_source_layer = lambda: "source-layer"
    owner._clear_history = Mock()
    owner._render_api_status = Mock()
    owner.api_session_changed = Mock()
    owner.load_history = Mock()
    state = [(('bridge', 'connection-a', 'nominal', 'user_b'), "http://db.example:8080")]
    requests, released = [], []

    def binding(layer):
        if isinstance(state[0], Exception):
            raise state[0]
        return state[0]

    def capture(layer):
        token, url = binding(layer)
        return sso.BridgeAuthContext(token, {"user": "user_b", "password": "synthetic-secret"}, url)

    def submit(description, work, finished):
        task = SimpleNamespace(cancel=Mock())
        requests.append(SimpleNamespace(work=work, finished=finished, task=task))
        return task

    def release(client):
        released.append(client)
        client.forget()

    monkeypatch.setattr(sso, "bridge_auth_binding", binding)
    monkeypatch.setattr(sso, "capture_bridge_auth_context", capture)
    monkeypatch.setattr(sso, "_submit", submit)
    monkeypatch.setattr(sso, "release_client", release)
    sync = sso.BridgeSessionSync(owner)
    return SimpleNamespace(owner=owner, sync=sync, state=state, requests=requests,
                           released=released, client=api_client)


def test_stale_completed_login_cannot_replace_current_identity(controller):
    c = controller
    c.sync.poll()
    c.state[0] = (('bridge', 'connection-b', 'nominal', 'user_b'), "http://db.example:8080")
    late = c.client()
    c.requests[0].finished(None, late)
    assert not late.connected
    c.owner.api_session_changed.assert_not_called()
    c.sync.poll()
    assert len(c.requests) == 2
    c.requests[0].task.cancel.assert_called_once()


def test_session_guard_blocks_request_before_next_watcher_tick(controller):
    c = controller
    c.sync.poll()
    client = c.client()
    c.requests[0].finished(None, client)
    client._opener = Mock()
    c.state[0] = (('bridge', 'connection-b', 'nominal', 'user_c'), "http://db.example:8080")
    with pytest.raises(FaroisNotAuthenticated):
        client.revert_change(UID, "FIELD", "synthetic local check")
    client._opener.open.assert_not_called()


def test_incompatible_initial_bridge_cannot_resume_previous_history_account(controller):
    c = controller
    c.state[0] = FaroisNotAuthenticated("Source not bound to current Bridge")
    c.sync.poll()
    assert c.sync.managed and not c.owner.api.connected
    c.owner.store.clear.assert_called_once()
    c.owner._clear_history.assert_called_once()
    assert c.requests == []


def test_unchanged_binding_does_not_repeat_http_login(controller):
    c = controller
    c.sync.poll()
    c.requests[0].finished(None, c.client())
    for _ in range(5):
        c.sync.poll()
    assert len(c.requests) == 1
    c.sync.poll(force=True)
    assert len(c.requests) == 2


def test_dispose_and_bridge_logout_invalidate_pending_login(controller):
    c = controller
    c.sync.poll()
    c.state[0] = None
    c.sync.poll()
    assert not c.owner.api.connected and not c.sync.current()
    c.sync.dispose()
    late = c.client()
    c.requests[0].finished(None, late)
    assert not late.connected
    c.owner.api_session_changed.assert_not_called()


def test_failed_login_is_cached_until_explicit_retry_or_new_bridge_generation(controller):
    c = controller
    c.sync.poll()
    c.requests[0].finished(FaroisNotAuthenticated("Credentials refused"), None)
    for _ in range(5):
        c.sync.poll()
    assert len(c.requests) == 1
    assert not c.owner.api.connected
    c.sync.poll(force=True)
    assert len(c.requests) == 2
