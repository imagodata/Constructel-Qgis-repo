"""Bind a human Farois session to the current nominal Bridge generation.

Bridge 2.5.3 has no HTTP session. The already entered nominal password is used
only in memory, on its canonical server, after PostgreSQL verifies the user.
No QGIS object or Bridge connection is used by a worker.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import sys
from urllib.parse import urlsplit
from uuid import UUID
from weakref import ref

from .farois_client import DEFAULT_API_URL, FaroisApiClient, FaroisApiError, FaroisNotAuthenticated
from ..db.bridge_connection import _bridge, bridge_session, session_token
from ..db.qgis_connection import capture_connection_context

_TASKS = set()


@dataclass(frozen=True)
class BridgeAuthContext:
    token: tuple = field(repr=False)
    parameters: dict = field(repr=False)
    api_base_url: str


def bridge_auth_binding(layer):
    """GUI only. Public canonical configuration, never the editable history API URL."""
    bridge_present = _bridge() is not None
    if layer is None or layer.providerType() != "postgres":
        if bridge_present:
            raise FaroisNotAuthenticated("Choisissez une couche PostgreSQL de la session Bridge.")
        return None
    from qgis.core import QgsDataSourceUri

    uri = QgsDataSourceUri(layer.source())
    session = bridge_session(uri)
    if session is None:
        if bridge_present:
            raise FaroisNotAuthenticated("La couche source n’est pas liée à la session nominative Bridge.")
        return None
    bridge, _connection, parameters = session
    if bridge._auth_mode != "nominal":
        raise FaroisNotAuthenticated("Bridge : une connexion nominative est requise pour l’accès administrateur.")
    module = sys.modules.get(type(bridge).__module__)
    expected = (
        str(getattr(module, "DEFAULT_HOST", "")),
        str(getattr(module, "DEFAULT_PORT", "5432")),
        str(getattr(module, "DEFAULT_DBNAME", "")),
    )
    actual = (str(parameters.get("host", "")), str(parameters.get("port", "5432")),
              str(parameters.get("dbname", "")))
    if not expected[0] or actual != expected:
        raise FaroisNotAuthenticated("Le serveur de la session Bridge ne correspond pas à sa configuration.")
    # This release's public Bridge configuration defines its DB server; Farois
    # is the canonical API service on that same server (no user-configured URL).
    canonical = urlsplit(DEFAULT_API_URL)
    host = expected[0]
    if any(char in host for char in "/@?#\\") or not host.strip():
        raise FaroisNotAuthenticated("Serveur Bridge non reconnu pour la connexion Farois.")
    address = f"[{host}]" if ":" in host else host
    base_url = f"{canonical.scheme}://{address}:{canonical.port}"
    return session_token(uri), base_url


def capture_bridge_auth_context(layer):
    binding = bridge_auth_binding(layer)
    if binding is None:
        return None
    token, base_url = binding
    context = capture_connection_context(layer)
    if context.bridge_token != token or not context.bridge_parameters:
        raise FaroisNotAuthenticated("La connexion Bridge a changé. Réessayez la synchronisation.")
    return BridgeAuthContext(token, dict(context.bridge_parameters), base_url)


def authenticate_bridge(context, *, connect=None, client_factory=FaroisApiClient):
    """Worker only: verify the nominal DB identity before sending any password."""
    client = None
    connection = None
    try:
        endpoint = urlsplit(context.api_base_url)
        canonical = urlsplit(DEFAULT_API_URL)
        if (
            context.token[2:] != ("nominal", context.parameters.get("user"))
            or context.parameters.get("sslmode") != "verify-full"
            or endpoint.scheme != canonical.scheme or endpoint.port != canonical.port
            or endpoint.hostname != context.parameters.get("host")
            or endpoint.username is not None or endpoint.password is not None
            or endpoint.path or endpoint.query or endpoint.fragment
        ):
            raise FaroisNotAuthenticated("Le serveur ou la connexion nominative Bridge n’est pas reconnu.")
        if connect is None:
            import psycopg2
            connect = psycopg2.connect
        connection = connect(**context.parameters)
        connection.autocommit = True
        with connection.cursor() as cursor:
            cursor.execute("SET statement_timeout = '10s'")
            cursor.execute(
                "SELECT i.user_id::text, u.email, i.user_role::text, session_user::text "
                "FROM public.current_verified_gis_user() i "
                "JOIN ref.users u ON u.id = i.user_id WHERE u.active IS TRUE"
            )
            row = cursor.fetchone()
        if not row or len(row) != 4 or row[3] != context.parameters.get("user"):
            raise FaroisNotAuthenticated("L’identité nominative Bridge n’a pas pu être vérifiée.")
        user_id, email, role, _login = row
        user_id = str(UUID(str(user_id)))
        if role in {"SYSTEM", "TEAM_LEADER"}:
            raise FaroisNotAuthenticated("Ce rôle n’est pas éligible à une connexion humaine Farois.")
        if not isinstance(email, str) or not email.strip():
            raise FaroisNotAuthenticated("Le compte nominatif Bridge n’a pas d’adresse Farois vérifiée.")
        client = client_factory(context.api_base_url)  # no persistent session store
        client.login(email, context.parameters["password"], remember=False)
        if (
            client.user_id != user_id or client.profile.role != role
            or client.permissions.get("user_id") != user_id
            or client.permissions.get("role") != role
        ):
            raise FaroisNotAuthenticated("L’identité Farois ne correspond pas au compte nominatif Bridge.")
        return client
    except FaroisApiError:
        if client is not None:
            client.logout()
        raise
    except Exception:
        if client is not None:
            client.logout()
        # A libpq error may contain credential or certificate paths.
        raise FaroisNotAuthenticated(
            "Impossible de vérifier la connexion Bridge pour l’accès Farois. Reconnectez-vous dans Bridge."
        ) from None
    finally:
        if connection is not None:
            connection.close()


def _submit(description, work, finished):
    from qgis.core import QgsApplication, QgsTask

    def complete(exception, result=None):
        _TASKS.discard(task)
        finished(exception, result)

    task = QgsTask.fromFunction(description, work, on_finished=complete)
    _TASKS.add(task)
    QgsApplication.taskManager().addTask(task)
    return task


def release_client(client):
    """Forget locally immediately; revoke this plugin's own session off GUI."""
    token = getattr(client, "_token", None)
    base_url = client.base_url
    client.forget()
    if token is None:
        return

    def revoke(task):
        owned = FaroisApiClient(base_url)
        owned._token = token
        owned.logout()

    try:
        _submit("Farois — fermeture de la session Historique", revoke, lambda *_: None)
    except Exception:
        # QGIS may already have destroyed its task manager during shutdown.
        # The local client was forgotten above and cannot issue more requests.
        return


class BridgeSessionSync:
    def __init__(self, owner):
        self.owner = ref(owner)
        self.managed = False
        self.binding = None
        self.task = None
        self.generation = 0
        self.disposed = False

    def _current_binding(self):
        owner = self.owner()
        return bridge_auth_binding(owner._resolve_source_layer()) if owner is not None else None

    def current(self):
        if not self.managed:
            return True
        try:
            return self.binding is not None and self._current_binding() == self.binding
        except Exception:
            return False

    def poll(self, force=False):
        owner = self.owner()
        if self.disposed or owner is None or not owner.is_usable():
            return
        was_managed = self.managed
        try:
            binding = self._current_binding()
        except Exception as exc:
            binding = None
            notice = str(exc)
        else:
            notice = "Bridge déconnecté : reconnectez-vous dans Bridge pour l’accès administrateur."
        if binding is None and not self.managed:
            # A matching shared/broken Bridge must never resume an old API login.
            if notice.startswith("Bridge déconnecté"):
                return
            self.managed = True
        if not force and binding == self.binding and was_managed:
            return
        if binding is not None:
            self.managed = True
        self.generation += 1
        generation = self.generation
        self.binding = binding
        if self.task is not None:
            self.task.cancel()
            self.task = None
        if owner.api is not None and owner.api.connected:
            release_client(owner.api)
        store = getattr(owner, "store", None)
        if store is not None:
            store.clear()
        owner._api_notice = notice if binding is None else "Farois : synchronisation avec Bridge…"
        owner._clear_history()
        scope = getattr(owner, "_signals", None)
        if scope is not None:
            scope.replace_database(None)
            owner.repository = None
            owner._repository_key = None
        owner._render_api_status()
        if binding is None:
            # Lack of an eligible human API session does not disable the
            # existing scoped PostgreSQL history/own-change path.
            owner.load_history(silent=True)
            return
        try:
            context = capture_bridge_auth_context(owner._resolve_source_layer())
            if context is None or (context.token, context.api_base_url) != binding:
                raise FaroisNotAuthenticated("La connexion Bridge a changé pendant la synchronisation.")
        except Exception as exc:
            owner._api_notice = str(exc)
            owner._render_api_status()
            return

        def work(task):
            return None if task.isCanceled() else authenticate_bridge(context)

        def finished(exception, client):
            panel = self.owner()
            if (
                self.disposed or panel is None or not panel.is_usable()
                or generation != self.generation or not self.current()
            ):
                if client is not None:
                    release_client(client)
                return
            self.task = None
            if exception is not None or client is None:
                panel._api_notice = (
                    f"Farois : synchronisation Bridge refusée — {exception}" if exception is not None
                    else "Synchronisation Bridge annulée."
                )
                panel._render_api_status()
                panel.load_history(silent=True)
                return
            client._session_guard = self.validate
            panel.api = client
            panel._api_notice = None
            panel.api_session_changed()

        self.task = _submit("Farois — connexion synchronisée avec Bridge", work, finished)

    def validate(self):
        if self.disposed or not self.current():
            raise FaroisNotAuthenticated("La connexion Bridge a changé. Actualisez la synchronisation Farois.")

    def dispose(self):
        self.disposed = True
        self.generation += 1
        if self.task is not None:
            self.task.cancel()
            self.task = None
        owner = self.owner()
        if self.managed and owner is not None and owner.api is not None:
            release_client(owner.api)
