"""Reuse a source layer's QGIS PostgreSQL credentials, including authcfg/service."""

from dataclasses import dataclass, field
from uuid import UUID

from .audit_repository import AuditRepository, IdentifierPolicy
from .errors import AuditRepositoryError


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


def capture_connection_context(layer):
    """GUI thread only: expand QGIS auth in memory, without connecting."""
    from qgis.core import QgsDataSourceUri

    uri = QgsDataSourceUri(layer.source())
    # Expansion is performed only in memory by QGIS' authentication manager.
    # Never persist or log this connection string.
    tls = {}
    if hasattr(uri, "hasParam"):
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
        uri.connectionInfo(True), tls, uri.schema(), uri.table()
    )


def repository_for_layer(layer):
    return repository_from_connection_context(capture_connection_context(layer))


def repository_from_connection_context(context):
    """No QGIS object access: safe for a QgsTask worker with its own connection."""
    try:
        import psycopg2
    except ImportError as exc:
        raise AuditRepositoryError(
            "Le Python de QGIS doit disposer de psycopg2 pour réutiliser la connexion PostgreSQL."
        ) from exc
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
        repository.refresh_capabilities()
        return repository
    except Exception:
        connection.close()
        raise
