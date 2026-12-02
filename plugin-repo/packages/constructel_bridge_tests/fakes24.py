"""Doublures du Bridge 2.4 (collections, migration 629) : connexion psycopg2
factice, erreurs PostgreSQL, fabriques de lignes brutes (dicts) et typées.

``FakeConn(script)`` : la réponse d'une requête est choisie par la première
clé du script contenue dans le SQL : liste de lignes (dicts : ``description``
tirée des clés ; tuples : rendus tels quels), exception (levée) ou appelable
``(sql, params) -> réponse``. Sans clé : aucune ligne. ``conn.calls`` journalise
``(sql, params)``.
"""
from __future__ import annotations

import types
from dataclasses import replace

from constructel_bridge import bridge_collections_store as store
from constructel_bridge.bridge_projets import ProjetInfo


class PgError(Exception):
    """psycopg2.Error factice : SQLSTATE, HINT, message, DETAIL."""

    def __init__(self, pgcode, hint="", message="erreur", detail=""):
        super().__init__(message)
        self.pgcode = pgcode
        self.diag = types.SimpleNamespace(message_hint=hint, message_primary=message, message_detail=detail)


class OperationalError(Exception):
    """Connexion perdue (socket mort) : classe nommée comme celle de psycopg2, sans SQLSTATE."""

    pgcode = None


LostError = OperationalError


class FakeCursor:
    def __init__(self, conn):
        self.conn = conn
        self.description = None
        self._rows = []
        self.closed = False

    def execute(self, sql, params=None):
        self.conn.calls.append((sql, params))
        answer = []
        for key, value in self.conn.script.items():
            if key in sql:
                answer = value
                break
        if callable(answer) and not isinstance(answer, BaseException):
            answer = answer(sql, params)
        if isinstance(answer, BaseException):
            raise answer
        rows = list(answer or [])
        if rows and isinstance(rows[0], dict):
            names = list(rows[0].keys())
            self.description = [(name,) for name in names]
            self._rows = [tuple(row.get(name) for name in names) for row in rows]
        else:
            self.description = None
            self._rows = [tuple(row) if isinstance(row, (list, tuple)) else (row,) for row in rows]

    def fetchall(self):
        rows, self._rows = self._rows, []
        return rows

    def fetchone(self):
        return self._rows.pop(0) if self._rows else None

    def close(self):
        self.closed = True


class FakeConn:
    def __init__(self, script=None):
        self.script = dict(script or {})
        self.calls = []
        self.closed = 0

    def cursor(self):
        return FakeCursor(self)


# -- lignes brutes (dicts, colonnes du contrat 629) -----------------------------------------

def collection(**kw):
    row = {"id": "c1", "name": "Outils GoFiber", "description": "", "owner": "sducournau",
           "owner_display": "Simon Ducournau", "projet_id": None, "projet_code": None, "projet_label": None,
           "share_project": False, "attached_qgis_project": None, "version": 1,
           "created_at": "2026-12-01T10:00:00+00:00", "updated_at": "2026-12-01T10:00:00+00:00",
           "my_role": "owner", "can_add": True, "reader_count": 0, "contributor_count": 0, "item_count": 0}
    row.update(kw)
    return row


def item(**kw):
    row = {"collection_id": "c1", "resource_id": "r1", "resource_owner": "sducournau",
           "resource_owner_display": "Simon Ducournau", "added_at": "2026-12-01T10:00:00+00:00",
           "operant": True, "is_mine": True, "widened": None}
    row.update(kw)
    return row


def resource(**kw):
    row = {"id": "r1", "name": "Export_B1", "kind": "script", "description": "", "owner": "sducournau",
           "owner_display": "Simon Ducournau", "version": 1, "sha256": "a" * 64,
           "created_at": "2026-12-01T10:00:00+00:00", "updated_at": "2026-12-01T10:00:00+00:00",
           "updated_by": "sducournau", "updated_by_display": "Simon Ducournau", "is_owner": True,
           "file_count": 0, "total_bytes": 10, "updated_by_user_id": "u1", "session_user_id": "u1",
           "collection_ids": []}
    row.update(kw)
    return row


# -- objets typés ---------------------------------------------------------------------------

def collection_row(**kw):
    return store.collection_from_dict(collection(**kw))


def item_row(**kw):
    return store.item_from_dict(item(**kw))


def resource_row(**kw):
    return store.resource_from_dict(resource(**kw))


def member(username="jlemaire", role="reader", **kw):
    base = store.MemberRow(username, kw.pop("display_name", "J. Lemaire"), kw.pop("unit", "SIG"), role,
                           kw.pop("operant", True))
    return replace(base, **kw) if kw else base


def snapshot(collections=(), items=(), resources=()):
    return store.CollectionsSnapshot(tuple(collections), tuple(items), tuple(resources))


def projet(code):
    return ProjetInfo(f"p-{code}", code, code.title(), None, ())
