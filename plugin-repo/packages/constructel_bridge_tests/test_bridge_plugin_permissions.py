"""Le plugin applique la decision du serveur, sans role deduit du poste."""

import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("bridge_plugin_permissions", Path(__file__).parents[1] / "constructel_bridge" / "bridge_plugin_permissions.py")
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class Connection:
    def __init__(self, installed=True, permissions=None, error=None):
        self.installed, self.permissions, self.error = installed, permissions, error
        self.calls = []
        self.closed = False

    def cursor(self):
        return self

    def execute(self, sql):
        self.calls.append(sql)
        if self.error:
            raise self.error

    def fetchone(self):
        return (self.installed,) if len(self.calls) == 1 else (self.permissions,)

    def close(self):
        self.closed = True


def test_old_database_has_no_new_access_policy():
    connection = Connection(installed=False)
    assert MOD.require_plugin_access(connection) is None
    assert len(connection.calls) == 1 and connection.closed


def test_authorized_role_can_connect():
    connection = Connection(permissions={"role": "DESIGNER", "farois_access": True})
    assert MOD.require_plugin_access(connection)["role"] == "DESIGNER"
    assert connection.closed


@pytest.mark.parametrize("permissions", [None, {}, {"role": "ADMIN"},
    {"role": "ADMIN", "farois_access": False}, {"farois_access": "true"}])
def test_missing_identity_or_revoked_permission_is_refused(permissions):
    connection = Connection(permissions=permissions)
    with pytest.raises(MOD.PluginAccessDenied, match="compte nominatif"):
        MOD.require_plugin_access(connection)
    assert connection.closed


def test_error_never_becomes_an_authorization():
    connection = Connection(error=RuntimeError("denied"))
    with pytest.raises(RuntimeError, match="denied"):
        MOD.require_plugin_access(connection)
    assert connection.closed
