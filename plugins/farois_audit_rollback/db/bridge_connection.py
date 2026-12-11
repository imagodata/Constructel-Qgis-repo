"""Optional adapter to the active Bridge 1.8–2.x session, without importing it.

Only a source on the exact same host/port/database can use the Bridge session.
Shared projects can carry another user's URI: the current Bridge login wins.
The audit plugin owns a separate connection; it never uses or closes Bridge's.
"""

import sys

from .errors import AuditRepositoryError

# Endpoint bindings only, never credentials. Keep a former Bridge source from
# silently reopening with the project's old identity after Bridge is unloaded.
_BRIDGE_ENDPOINTS = set()


def _unavailable():
    return AuditRepositoryError(
        "La session Constructel Bridge est fermée. Reconnectez-vous dans le Bridge, puis actualisez l'historique."
    )


def _bridge():
    try:
        from qgis.utils import plugins
    except ImportError:
        return None
    return plugins.get("constructel_bridge")


def _endpoint(host, port, database):
    return str(host or ""), str(port or "5432"), str(database or "")


def bridge_session(uri):
    """Return a matching session, or None for an unrelated/standalone source.

    Once matched, an unavailable session is an error, never a fallback to the
    URI's possibly shared or former credentials. No password is read here.
    """
    if not all(hasattr(uri, name) for name in ("host", "port", "database")):
        return None
    source = _endpoint(uri.host(), uri.port(), uri.database())
    # Service-only sources remain managed by QGIS/libpq; never guess their host.
    if not source[0] or not source[2]:
        return None
    bridge = _bridge()
    if bridge is None:
        if source in _BRIDGE_ENDPOINTS:
            raise _unavailable()
        return None
    connection = getattr(bridge, "_conn", None)
    params = None
    if connection is not None and not connection.closed:
        params = connection.get_dsn_parameters()  # libpq deliberately omits password
        target = _endpoint(params.get("host"), params.get("port"), params.get("dbname"))
    else:
        # Needed after disconnect/unload too: do not reopen the layer's old login.
        module = sys.modules.get(type(bridge).__module__)
        target = _endpoint(
            getattr(module, "DEFAULT_HOST", ""),
            getattr(module, "DEFAULT_PORT", ""),
            getattr(module, "DEFAULT_DBNAME", ""),
        )
    if source != target:
        if source in _BRIDGE_ENDPOINTS:
            raise _unavailable()
        return None
    _BRIDGE_ENDPOINTS.add(source)
    if not getattr(bridge, "_connected", False) or params is None:
        raise _unavailable()
    mode = getattr(bridge, "_auth_mode", None)
    if mode not in {"nominal", "shared"}:
        raise AuditRepositoryError("Mode de connexion Constructel Bridge non reconnu.")
    if mode == "nominal" and params.get("user") != getattr(bridge, "_pg_login", None):
        raise AuditRepositoryError(
            "L'identité de la session Constructel Bridge a changé. Reconnectez-vous."
        )
    return bridge, connection, params


def session_token(uri):
    session = bridge_session(uri)
    if session is None:
        return None
    bridge, connection, params = session
    return id(bridge), id(connection), bridge._auth_mode, params.get("user")


def capture_bridge_connection(uri):
    """GUI thread only: capture the current login/TLS for an independent worker."""
    session = bridge_session(uri)
    if session is None:
        return None
    bridge, _, params = session
    password = getattr(
        bridge, "_ad_password" if bridge._auth_mode == "nominal" else "_password", None
    )
    if not isinstance(password, str):
        raise AuditRepositoryError(
            "La connexion Constructel Bridge doit être renouvelée avant d'ouvrir l'historique."
        )
    params = dict(params)
    params.update(
        password=password, connect_timeout=5, application_name="QGIS Farois Historique"
    )
    return params


def connect_from_bridge(uri, connect):
    params = capture_bridge_connection(uri)
    if params is None:
        return None
    try:
        return connect(**params)
    except Exception:
        # A driver error may contain a DSN, password or local certificate path.
        raise AuditRepositoryError(
            "Impossible d'ouvrir l'historique avec la session Constructel Bridge. Vérifiez la connexion dans le Bridge."
        ) from None


def session_guard(uri, token):
    """Capture no secrets; reject an old identity before every database access."""

    def validate():
        if session_token(uri) != token:
            raise AuditRepositoryError(
                "La session Constructel Bridge a changé. Actualisez l'historique avant de continuer."
            )

    return validate
