"""Safe, parameterized access to the Farois audit/undo PostgreSQL contract."""

import re
from datetime import datetime
from uuid import UUID
from .errors import InvalidIdentifierError, UndoEngineUnavailable, UndoRejected

IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
DEFAULT_SCHEMAS = frozenset({"wyre", "orange", "proximus", "audit"})


class IdentifierPolicy:
    def __init__(
        self, allowed_schemas=DEFAULT_SCHEMAS, allowed_tables=None, allowed_columns=None
    ):
        self.allowed_schemas = {str(x).lower() for x in allowed_schemas}
        self.allowed_tables = {str(x).lower() for x in (allowed_tables or ())}
        self.allowed_columns = {str(x).lower() for x in (allowed_columns or ())}

    def validate(self, schema_name, table_name, column_name=None):
        values = (
            (schema_name, table_name)
            if column_name is None
            else (schema_name, table_name, column_name)
        )
        if any(not isinstance(v, str) or not IDENTIFIER.fullmatch(v) for v in values):
            raise InvalidIdentifierError("Identifiant SQL invalide")
        if schema_name.lower() not in self.allowed_schemas:
            raise InvalidIdentifierError("Schéma hors périmètre autorisé")
        if self.allowed_tables and table_name.lower() not in self.allowed_tables:
            raise InvalidIdentifierError("Table hors allowlist")
        if (
            column_name
            and self.allowed_columns
            and column_name.lower() not in self.allowed_columns
        ):
            raise InvalidIdentifierError("Colonne hors allowlist")


HISTORY_SQL = (
    "SELECT * FROM audit.v_undo_candidates "
    "WHERE schema_name = %s AND table_name = %s AND record_id = %s"
)


class AuditRepository:
    def __init__(self, connection, policy=None, session_guard=None):
        self.connection, self.policy = connection, policy or IdentifierPolicy()
        self.engine_available = None
        self.engine_contract = None
        self.plugin_permissions_available = False
        self._session_guard = session_guard

    def validate_session(self):
        if self._session_guard is not None:
            try:
                self._session_guard()
            except Exception:
                self.close()
                raise

    def close(self):
        self.connection.close()

    def refresh_capabilities(self):
        cur = self._cursor()
        try:
            cur.execute(
                """
                SELECT to_regclass('audit.v_undo_candidates') IS NOT NULL
                   AND to_regclass('audit.undo_log') IS NOT NULL
                   AND has_schema_privilege(current_user, 'audit', 'USAGE')
                   AND has_table_privilege(current_user, to_regclass('audit.v_undo_candidates'), 'SELECT')
                   AND to_regprocedure('audit.revert_transaction(uuid,text)') IS NOT NULL
                   AND has_function_privilege(current_user,
                         to_regprocedure('audit.revert_change(uuid,text)'), 'EXECUTE')
                   AND has_function_privilege(current_user,
                         to_regprocedure('audit.revert_transaction(uuid,text)'), 'EXECUTE'),
                   CASE
                     WHEN p.prorettype = 'jsonb'::regtype AND p.proargnames[2] = 'p_mode'
                      AND t.prorettype = 'jsonb'::regtype AND t.proargnames[2] = 'p_mode'
                      AND to_regprocedure('audit.fn_undo_caller()') IS NOT NULL
                      AND to_regprocedure('audit.undo_window()') IS NOT NULL
                      AND has_function_privilege(current_user, to_regprocedure('audit.fn_undo_caller()'), 'EXECUTE')
                      AND has_function_privilege(current_user, to_regprocedure('audit.undo_window()'), 'EXECUTE')
                      THEN 'legacy_field'
                     WHEN p.prorettype = 'uuid'::regtype AND t.prorettype = 'uuid'::regtype
                      AND to_regprocedure('audit.undo_candidates(name,name,uuid,integer)') IS NOT NULL
                      AND has_function_privilege(current_user,
                            to_regprocedure('audit.undo_candidates(name,name,uuid,integer)'), 'EXECUTE')
                      THEN 'reason'
                     ELSE 'unsupported'
                   END,
                   to_regprocedure('audit.current_plugin_permissions()') IS NOT NULL
                  FROM (SELECT 1) probe
                  LEFT JOIN pg_catalog.pg_proc p
                    ON p.oid = to_regprocedure('audit.revert_change(uuid,text)')
                  LEFT JOIN pg_catalog.pg_proc t
                    ON t.oid = to_regprocedure('audit.revert_transaction(uuid,text)')
                """,
                (),
            )
            row = cur.fetchone()
            self.engine_contract = row[1] if row and len(row) > 1 else "unsupported"
            self.plugin_permissions_available = bool(row and len(row) > 2 and row[2])
            self.engine_available = bool(
                row and row[0] and self.engine_contract != "unsupported"
            )
            return self.engine_available
        finally:
            cur.close()

    def _cursor(self):
        self.validate_session()
        return self.connection.cursor()

    def _history_view(self, *, include_cascade_count=True):
        if self.engine_available is None:
            self.refresh_capabilities()
        history_allowed = (
            "COALESCE((audit.current_plugin_permissions() ->> 'history_access')::BOOLEAN, FALSE)"
            if self.plugin_permissions_available else "TRUE"
        )
        if not self.engine_available:
            if not self.plugin_permissions_available:
                return "audit.v_operator_changes_scoped"
            return f"(SELECT * FROM audit.v_operator_changes_scoped WHERE {history_allowed}) history"
        if self.engine_contract != "legacy_field":
            if self.plugin_permissions_available:
                return f"(SELECT * FROM audit.v_undo_candidates WHERE {history_allowed}) history"
            return "audit.v_undo_candidates"
        # All business data comes from the existing scoped view, including rows
        # not eligible for undo. Eligibility is evaluated with the real server
        # identity; neither a QGIS username nor an actor label grants authority.
        own_denial = (
            "WHEN NOT COALESCE((audit.current_plugin_permissions() ->> 'rollback_own')::BOOLEAN, FALSE) "
            "THEN 'Annulation de vos changements désactivée par l’administrateur'"
            if self.plugin_permissions_available else ""
        )
        cascade_projection = (
            "GREATEST((SELECT count(*) FROM audit.v_undo_candidates sibling "
            "WHERE sibling.transaction_id = u.transaction_id "
            "AND NOT sibling.already_undone), 1) - 1 AS cascade_count,"
            if include_cascade_count else ""
        )
        return f"""(
            SELECT s.*, u.transaction_id, u.author_id AS undo_author_id,
                   COALESCE(u.already_undone, FALSE) AS already_undone,
                   u.change_id IS NOT NULL AS in_engine,
                   {cascade_projection}
                   eligibility.reason = '' AS can_undo,
                   eligibility.reason AS refusal_reason
              FROM audit.v_operator_changes_scoped s
              LEFT JOIN audit.v_undo_candidates u ON u.change_id = s.change_id
              CROSS JOIN audit.fn_undo_caller() caller
              CROSS JOIN LATERAL (
                SELECT CASE
                  WHEN u.change_id IS NULL THEN 'Changement hors périmètre du moteur'
                  WHEN u.already_undone THEN 'Modification déjà annulée'
                  {own_denial}
                  WHEN NOT caller.is_admin AND caller.caller_id IS NULL
                    THEN 'Identité PostgreSQL non reconnue pour annuler'
                  WHEN NOT caller.is_admin AND u.author_id IS NULL THEN 'Auteur non identifié'
                  WHEN NOT caller.is_admin AND caller.caller_id IS DISTINCT FROM u.author_id
                    THEN 'Modification effectuée par un autre utilisateur'
                  WHEN NOT caller.is_admin AND u.changed_at < clock_timestamp() - audit.undo_window()
                    THEN 'Modification hors délai'
                  WHEN u.operation <> 'UPDATE' THEN 'Cette version annule uniquement les modifications UPDATE'
                  ELSE '' END AS reason
              ) eligibility
             WHERE {history_allowed}
        ) history"""

    def _read_history(self, sql, params):
        cur = self._cursor()
        try:
            cur.execute(sql, params)
            rows = cur.fetchall()
            names = [item[0] for item in cur.description] if cur.description else []
            return [
                dict(zip(names, row)) if not isinstance(row, dict) else row
                for row in rows
            ]
        finally:
            cur.close()

    @staticmethod
    def _limit(limit):
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("La limite doit être un entier entre 1 et 1000.")
        return limit

    @staticmethod
    def _contains(value):
        """Un champ de recherche est du texte, jamais un motif SQL fourni par le client."""
        if not isinstance(value, str) or len(value) > 500:
            raise ValueError("Un filtre doit être un texte de 500 caractères maximum.")
        value = value.strip()
        if not value:
            return None
        return "%" + value.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"

    @staticmethod
    def _history_cursor(before):
        if not isinstance(before, (tuple, list)) or len(before) != 2:
            raise ValueError("Curseur d'historique invalide. Actualisez la recherche.")
        timestamp, change_id = before
        if isinstance(timestamp, str):
            try:
                timestamp = datetime.fromisoformat(timestamp)
            except ValueError:
                raise ValueError("Date du curseur d'historique invalide.") from None
        if timestamp is not None and not isinstance(timestamp, datetime):
            raise ValueError("Date du curseur d'historique invalide.")
        try:
            change_id = str(UUID(str(change_id)))
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Identifiant du curseur d'historique invalide.") from None
        return timestamp, change_id

    def history_page(
        self, schema_name=None, table_name=None, record_id=None, *,
        user="", provenance="", column="", cancelable_only=False,
        before=None, limit=200, admin_view=False, admin_user_id=None,
        admin_rollback_own=True,
    ):
        """Recherche dans tout le périmètre SQL, puis pagination stable sans OFFSET.

        Les paramètres admin ne changent que le filtre d'affichage : PostgreSQL
        et l'API revérifient toujours les permissions au moment d'une annulation.
        Le comptage des cascades est effectué après LIMIT, uniquement pour la page.
        """
        limit = self._limit(limit)
        if (schema_name is None) != (table_name is None):
            raise ValueError("Le schéma et la table doivent être fournis ensemble.")
        if schema_name is not None:
            self.policy.validate(schema_name, table_name)
        if record_id is not None:
            if schema_name is None:
                raise ValueError("Un historique d'objet nécessite une couche source.")
            try:
                record_id = str(UUID(str(record_id)))
            except (ValueError, TypeError, AttributeError):
                raise ValueError("L'identifiant de l'objet doit être un UUID.") from None
        if any(type(value) is not bool for value in (cancelable_only, admin_view, admin_rollback_own)):
            raise ValueError("Les options d'historique doivent être des booléens.")
        patterns = [self._contains(value) for value in (user, provenance, column)]
        cursor = self._history_cursor(before) if before is not None else None
        if self.engine_available is None:
            self.refresh_capabilities()
        if cancelable_only and not self.engine_available:
            return {"items": [], "next_cursor": None}
        legacy = self.engine_available and self.engine_contract == "legacy_field"
        where, params = [], []
        if schema_name is not None:
            where += ["h.schema_name = %s", "h.table_name = %s"]
            params += [schema_name, table_name]
        if record_id is not None:
            where.append("h.record_id = %s::uuid")
            params.append(record_id)
        # Le contrat 442 enrichi et le contrat alternatif reason exposent actor.
        # Un candidat brut du contrat 442 expose seulement author_id.
        raw_candidates = self.engine_available and self.engine_contract not in {"legacy_field", "reason"}
        actor = "h.author_id::text" if raw_candidates else "h.actor"
        source = "h.change_source::text" if raw_candidates else "h.provenance"
        for expression, pattern in zip((actor, source), patterns[:2]):
            if pattern is not None:
                where.append(f"COALESCE({expression}, '') ILIKE %s ESCAPE '!' ")
                params.append(pattern)
        if patterns[2] is not None:
            where.append("EXISTS (SELECT 1 FROM unnest(h.changed_columns) AS changed_column(name) "
                         "WHERE changed_column.name ILIKE %s ESCAPE '!')")
            params.append(patterns[2])
        if cancelable_only:
            if admin_view and legacy:
                where += ["h.in_engine", "NOT h.already_undone", "h.operation IN ('UPDATE', 'INSERT', 'DELETE')"]
                if not admin_rollback_own:
                    try:
                        admin_user_id = str(UUID(str(admin_user_id)))
                    except (ValueError, TypeError, AttributeError):
                        raise ValueError("Identité administrateur indisponible pour cette recherche.") from None
                    where.append("h.undo_author_id IS DISTINCT FROM %s::text")
                    params.append(admin_user_id)
            else:
                where.append("h.can_undo")
        if cursor is not None:
            timestamp, change_id = cursor
            if timestamp is None:
                where.append("h.changed_at IS NULL AND h.change_id < %s::uuid")
                params.append(change_id)
            else:
                where.append("((h.changed_at, h.change_id) < (%s, %s::uuid) OR h.changed_at IS NULL)")
                params += [timestamp, change_id]
        sql = (
            "SELECT h.* FROM (SELECT * FROM "
            + self._history_view(include_cascade_count=False) + ") h"
        )
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY h.changed_at DESC NULLS LAST, h.change_id DESC LIMIT %s"
        params.append(limit + 1)
        if legacy:
            sql = (
                "WITH history_page_source AS MATERIALIZED (" + sql + ") "
                "SELECT page.*, GREATEST((SELECT count(*) FROM audit.v_undo_candidates sibling "
                "WHERE sibling.transaction_id = page.transaction_id AND NOT sibling.already_undone), "
                "1) - 1 AS cascade_count FROM history_page_source page "
                "ORDER BY page.changed_at DESC NULLS LAST, page.change_id DESC"
            )
        rows = self._read_history(sql, tuple(params))
        more = len(rows) > limit
        items = rows[:limit]
        next_cursor = None
        if more and items:
            last = items[-1]
            next_cursor = self._history_cursor((last.get("changed_at"), last.get("change_id")))
        return {"items": items, "next_cursor": next_cursor}

    def layer_history(self, schema_name, table_name, limit=200):
        self.policy.validate(schema_name, table_name)
        if self.engine_available is None:
            self.refresh_capabilities()
        if self.engine_available and self.engine_contract == "reason":
            return self._read_history(
                "SELECT * FROM audit.undo_candidates(%s::name, %s::name, NULL::uuid, %s) "
                "ORDER BY changed_at DESC, change_id DESC",
                (schema_name, table_name, self._limit(limit)),
            )
        return self._read_history(
            "SELECT * FROM "
            + self._history_view()
            + " WHERE schema_name = %s AND table_name = %s ORDER BY changed_at DESC LIMIT %s",
            (schema_name, table_name, self._limit(limit)),
        )

    def visible_history(self, limit=200):
        # This is still the database-scoped endpoint. Never read audit.changes.
        if self.engine_available is None:
            self.refresh_capabilities()
        if self.engine_available and self.engine_contract == "reason":
            return self._read_history(
                "SELECT * FROM audit.undo_candidates(NULL::name, NULL::name, NULL::uuid, %s) "
                "ORDER BY changed_at DESC, change_id DESC",
                (self._limit(limit),),
            )
        return self._read_history(
            "SELECT * FROM "
            + self._history_view()
            + " ORDER BY changed_at DESC LIMIT %s",
            (self._limit(limit),),
        )

    def history(
        self,
        schema_name,
        table_name,
        record_id,
        *,
        user="",
        provenance="",
        column="",
        cancelable_only=False,
    ):
        self.policy.validate(schema_name, table_name)
        if self.engine_available is None:
            self.refresh_capabilities()
        if self.engine_available and self.engine_contract == "reason":
            return self._read_history(
                "SELECT * FROM audit.undo_candidates(%s::name, %s::name, %s::uuid, %s) "
                "ORDER BY changed_at DESC, change_id DESC",
                (schema_name, table_name, record_id, 1000),
            )
        sql = (
            "SELECT * FROM "
            + self._history_view()
            + " WHERE schema_name = %s AND table_name = %s AND record_id = %s"
        )
        params = (schema_name, table_name, record_id)
        cur = self._cursor()
        try:
            cur.execute(sql + " ORDER BY changed_at DESC", params)
            rows = cur.fetchall()
            names = [item[0] for item in cur.description] if cur.description else []
            return [
                dict(zip(names, row)) if not isinstance(row, dict) else row
                for row in rows
            ]
        except Exception as exc:
            if getattr(exc, "pgcode", None) == "42P01" and self.engine_available:
                raise UndoEngineUnavailable(
                    "Le moteur d’annulation Farois est indisponible pour cette connexion "
                    "(installation, contrat ou droits PostgreSQL)."
                ) from exc
            raise
        finally:
            cur.close()

    def _call(self, function, change_id, reason):
        self.validate_session()
        if not reason or not str(reason).strip():
            raise UndoRejected("Un motif est obligatoire.")
        if self.engine_available is None:
            self.refresh_capabilities()
        if not self.engine_available:
            raise UndoEngineUnavailable(
                "Le moteur d’annulation Farois est indisponible pour cette connexion "
                "(installation, contrat ou droits PostgreSQL)."
            )
        # Reads use autocommit. A legacy FIELD revert may write some fields
        # before reporting conflicts, so its result must be checked in a real
        # transaction BEFORE committing any change.
        previous_autocommit = getattr(self.connection, "autocommit", None)
        if previous_autocommit is not None:
            self.connection.autocommit = False
        cur = None
        try:
            cur = self._cursor()
            if self.engine_contract == "legacy_field":
                cur.execute(
                    "SELECT set_config('app.undo_reason', %s, true)", (reason.strip(),)
                )
            argument = (
                "FIELD" if self.engine_contract == "legacy_field" else reason.strip()
            )
            cur.execute("SELECT " + function + "(%s, %s)", (change_id, argument))
            row = cur.fetchone()
            result = row[0] if row else None
            if result is None:
                raise UndoRejected("La base n'a pas confirmé l'annulation.")
            if self.engine_contract == "legacy_field" and not isinstance(result, dict):
                raise UndoRejected(
                    "Le moteur n'a pas retourné de rapport d'annulation valide."
                )
            if self.engine_contract == "reason":
                try:
                    UUID(str(result))
                except (ValueError, TypeError, AttributeError):
                    raise UndoRejected(
                        "La base n'a pas retourné d'identifiant d'annulation valide."
                    ) from None
            self._validate_result(result)
            self.connection.commit()
            return result
        except Exception:
            self.connection.rollback()
            raise
        finally:
            if cur is not None:
                cur.close()
            if previous_autocommit is not None:
                self.connection.autocommit = previous_autocommit

    @classmethod
    def _validate_result(cls, result):
        if not isinstance(result, dict):
            return
        if result.get("success") is False or result.get("conflicts"):
            raise UndoRejected("Conflit détecté : aucune modification n'a été annulée.")
        changes = result.get("changes")
        if changes is not None:
            if not isinstance(changes, list) or not changes:
                raise UndoRejected(
                    "Cette transaction ne contient plus de modification annulable."
                )
            for change in changes:
                if not isinstance(change, dict):
                    raise UndoRejected(
                        "Le moteur n'a pas retourné de rapport d'annulation valide."
                    )
                cls._validate_result(change)
        elif not (
            result.get("reverted") or result.get("restored") or result.get("deleted")
        ):
            raise UndoRejected("La base n'a effectué aucune annulation.")

    def revert_change(self, change_id, reason):
        return self._call("audit.revert_change", change_id, reason)

    def revert_transaction(self, transaction_id, reason):
        return self._call("audit.revert_transaction", transaction_id, reason)
