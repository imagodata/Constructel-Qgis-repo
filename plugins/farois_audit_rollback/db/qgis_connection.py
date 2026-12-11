"""Reuse a source layer's QGIS PostgreSQL credentials, including authcfg/service."""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from .audit_repository import AuditRepository, IdentifierPolicy
from .errors import AuditRepositoryError
from .bridge_connection import capture_bridge_connection, session_guard, session_token


def repository_context_key(layer):
    from qgis.core import QgsDataSourceUri
    return layer.id(), hash(layer.source()), session_token(QgsDataSourceUri(layer.source()))


def selected_context(layer):
    from qgis.core import QgsDataSourceUri

    if layer is None or layer.type() != 0 or layer.providerType() != "postgres":
        raise ValueError("Choisissez une couche PostgreSQL.")
    if layer.selectedFeatureCount() != 1:
        raise ValueError("Sélectionnez exactement un objet dans la couche source.")
    selected_ids = (
        set(layer.selectedFeatureIds()) if hasattr(layer, "selectedFeatureIds") else None
    )
    if selected_ids is not None and len(selected_ids) != 1:
        raise ValueError("La sélection a changé. Sélectionnez de nouveau un seul objet.")
    # The selection count can outlive a provider feature (deleted, filtered or
    # reloaded). An empty iterator is a normal stale selection, not a Qt error.
    feature = next(layer.getSelectedFeatures(), None)
    if feature is None or (hasattr(feature, "isValid") and not feature.isValid()):
        raise ValueError(
            "L'objet sélectionné n'est plus disponible. "
            "Actualisez la couche et sélectionnez-le à nouveau."
        )
    uri = QgsDataSourceUri(layer.source())
    fields = layer.fields()
    indexes = list(layer.dataProvider().pkAttributeIndexes())
    if len(indexes) != 1:
        raise ValueError("La couche doit exposer une clé primaire simple.")
    try:
        key_name = fields[indexes[0]].name()
    except (IndexError, KeyError) as exc:
        raise ValueError("La clé primaire n'est plus disponible. Actualisez la couche.") from exc
    # Farois audit identifies records by UUID, not by QGIS' numeric feature id.
    candidates = [key_name]
    if fields.indexFromName("id") >= 0 and key_name != "id":
        candidates.append("id")
    for name in candidates:
        try:
            record_id = str(UUID(str(feature[name])))
        except (ValueError, TypeError, AttributeError, KeyError, IndexError):
            continue
        # Do not return an object's context if QGIS changed the selection while
        # the provider materialized it, including a replacement with count == 1.
        if layer.selectedFeatureCount() != 1 or (
            selected_ids is not None
            and (
                set(layer.selectedFeatureIds()) != selected_ids
                or (hasattr(feature, "id") and feature.id() not in selected_ids)
            )
        ):
            raise ValueError("La sélection a changé. Sélectionnez de nouveau un seul objet.")
        IdentifierPolicy(allowed_tables={uri.table()}, allowed_columns={name}).validate(
            uri.schema(), uri.table(), name
        )
        return layer, uri.schema(), uri.table(), record_id
    raise ValueError(
        "Aucune clé UUID Farois n'est disponible dans les attributs sélectionnés."
    )


def layer_context(layer):
    from qgis.core import QgsDataSourceUri

    if layer is None or layer.type() != 0 or layer.providerType() != "postgres":
        raise ValueError("Choisissez une couche PostgreSQL.")
    uri = QgsDataSourceUri(layer.source())
    IdentifierPolicy(allowed_tables={uri.table()}).validate(uri.schema(), uri.table())
    return layer, uri.schema(), uri.table(), None


@dataclass(frozen=True)
class ConnectionContext:
    connection_info: str = field(repr=False)
    tls: dict = field(repr=False)
    schema_name: str
    table_name: str
    bridge_parameters: dict | None = field(default=None, repr=False)
    bridge_token: tuple | None = field(default=None, repr=False)


def capture_connection_context(layer):
    """GUI thread only: expand QGIS auth in memory, without connecting."""
    from qgis.core import QgsDataSourceUri

    uri = QgsDataSourceUri(layer.source())
    token = session_token(uri)
    bridge_parameters = capture_bridge_connection(uri)
    # Expansion is performed only in memory by QGIS' authentication manager.
    # Never persist or log this connection string.
    tls = {}
    if bridge_parameters is None and hasattr(uri, "hasParam"):
        # QGIS connectionInfo excludes generic URI parameters, including explicit
        # certificate paths. Keep these when the provider source carries them.
        for key in (
            "sslcert",
            "sslkey",
            "sslrootcert",
            "sslcrl",
            "sslcrldir",
            "passfile",
        ):
            if uri.hasParam(key):
                value = uri.param(key)
                if value:
                    tls[key] = value
    return ConnectionContext(
        "" if bridge_parameters is not None else uri.connectionInfo(True),
        tls, uri.schema(), uri.table(), bridge_parameters, token
    )


def repository_for_layer(layer):
    context = capture_connection_context(layer)
    repository = repository_from_connection_context(context)
    bind_repository_session(repository, layer, context.bridge_token)
    return repository


def bind_repository_session(repository, layer, token):
    """GUI thread only: bind the live Bridge guard after a worker returns."""
    from qgis.core import QgsDataSourceUri
    repository._session_guard = session_guard(QgsDataSourceUri(layer.source()), token)
    repository.validate_session()


def repository_from_connection_context(context):
    """No QGIS object access: safe for a QgsTask worker with its own connection."""
    try:
        import psycopg2
    except ImportError as exc:
        raise AuditRepositoryError(
            "Le Python de QGIS doit disposer de psycopg2 pour réutiliser la connexion PostgreSQL."
        ) from exc
    if context.bridge_parameters is not None:
        try:
            connection = psycopg2.connect(**context.bridge_parameters)
        except Exception:
            raise AuditRepositoryError(
                "Impossible d’ouvrir l’historique avec la session Constructel Bridge. "
                "Vérifiez la connexion dans le Bridge."
            ) from None
    else:
        connection = psycopg2.connect(context.connection_info, connect_timeout=5, **context.tls)
    connection.autocommit = True
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                "SELECT a.attname FROM pg_catalog.pg_attribute a "
                "JOIN pg_catalog.pg_class c ON c.oid = a.attrelid "
                "JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = %s AND c.relname = %s "
                "AND c.relkind IN ('r', 'p', 'v', 'm', 'f') "
                "AND a.attnum > 0 AND NOT a.attisdropped",
                (context.schema_name, context.table_name),
            )
            columns = {row[0] for row in cursor.fetchall()}
        finally:
            cursor.close()
        if not columns:
            raise AuditRepositoryError(
                "La table source n'est pas disponible dans cette connexion."
            )
        repository = AuditRepository(
            connection,
            IdentifierPolicy(allowed_tables={context.table_name}, allowed_columns=columns),
        )
        repository.connection_label = (
            "Connexion de la session Constructel Bridge : OK. "
            if context.bridge_parameters is not None
            else "Connexion PostgreSQL de la couche : OK. "
        )
        repository.refresh_capabilities()
        return repository
    except Exception:
        connection.close()
        raise
