"""Pagination/query safety across the supported history server contracts."""

from datetime import datetime
from uuid import UUID

import pytest
from plugins.farois_audit_rollback.db.audit_repository import AuditRepository

STAMP = datetime(2026, 12, 11, 9, 0, 0, 123456)
ADMIN_ID = "00000000-0000-4000-8000-000000000001"


def ident(number):
    return str(UUID(int=number))


class Cursor:
    description = None

    def __init__(self, rows):
        self.rows, self.calls, self.closed = rows, [], False

    def execute(self, sql, params):
        self.calls.append((sql, params))

    def fetchall(self):
        return self.rows

    def close(self):
        self.closed = True


def repository(rows=(), contract="legacy_field"):
    cursor = Cursor(rows)

    class Connection:
        def cursor(self):
            return cursor

    repo = AuditRepository(Connection())
    repo.engine_available = contract != "missing"
    repo.engine_contract = contract
    repo.plugin_permissions_available = True
    return repo, cursor


def row(number, stamp=STAMP):
    return {"change_id": ident(number), "changed_at": stamp, "actor": "Alice"}


def test_equal_timestamps_keep_uuid_order_and_cursor_of_last_visible_row():
    rows = [row(number) for number in (50, 40, 30, 20)]
    repo, cursor = repository(rows)
    first = repo.history_page(limit=3)
    assert first["items"] == rows[:3]
    assert first["next_cursor"] == (STAMP, ident(30))
    assert rows[-1] not in first["items"]
    sql, params = cursor.calls[-1]
    assert "ORDER BY" in sql and "DESC" in sql and "NULLS LAST" in sql
    assert "change_id" in sql[sql.rfind("ORDER BY"):]
    assert params[-1] == 4  # One look-ahead row, never an unbounded page.
    assert cursor.closed


def test_last_short_page_stops_without_an_extra_empty_fetch():
    repo, _ = repository([row(4), row(3)])
    page = repo.history_page(limit=3)
    assert len(page["items"]) == 2 and page["next_cursor"] is None


def test_next_page_binds_full_precision_cursor_with_strict_comparison():
    repo, cursor = repository([row(20)])
    repo.history_page(before=(STAMP, ident(30)), limit=3)
    sql, params = cursor.calls[-1]
    assert "OFFSET" not in sql.upper()
    assert STAMP in params and ident(30) in tuple(str(value) for value in params)
    assert "<" in sql and "changed_at IS NULL" in sql
    assert str(STAMP) not in sql and ident(30) not in sql


def test_cursor_can_continue_inside_null_timestamp_tail():
    repo, cursor = repository([row(30, None), row(20, None), row(10, None)])
    page = repo.history_page(before=(None, ident(40)), limit=2)
    assert page["next_cursor"] == (None, ident(20))
    sql, params = cursor.calls[-1]
    assert "changed_at IS NULL" in sql and "<" in sql
    assert ident(40) in tuple(str(value) for value in params)


@pytest.mark.parametrize("contract", ["legacy_field", "reason", "missing"])
def test_user_search_is_literal_parameterized_and_applied_before_page_limit(contract):
    term = "Alice%_!'; SELECT secret"
    repo, cursor = repository(contract=contract)
    repo.history_page(user=term, limit=7)
    sql, params = cursor.calls[-1]
    assert term not in sql and "SELECT secret" not in sql
    assert "%Alice!%!_!!'; SELECT secret%" in params
    assert "ILIKE" in sql and "ESCAPE" in sql
    assert sql.rfind("ILIKE") < sql.rfind("LIMIT")
    assert "audit.changes" not in sql
    assert "history_access" in sql
    assert params[-1] == 8
    if contract == "reason":
        # A finite limit INSIDE the function would search only the first page.
        assert "audit.v_undo_candidates" in sql
        assert "audit.undo_candidates(" not in sql or "NULL::integer" in sql


def test_all_filters_and_object_scope_are_bound_without_restricting_to_page_one():
    repo, cursor = repository()
    record = ident(99)
    repo.history_page("wyre", "structures", record, user="Alice", provenance="MAN%UAL",
                      column="status_code", before=(STAMP, ident(20)), limit=10)
    sql, params = cursor.calls[-1]
    assert all(value in params for value in ("wyre", "structures", record, "%Alice%", "%MAN!%UAL%", "%status!_code%"))
    assert "Alice" not in sql and record not in sql
    assert "schema_name" in sql and "table_name" in sql and "record_id" in sql
    assert "OFFSET" not in sql.upper()
    assert params[-1] == 11


@pytest.mark.parametrize("limit", [True, False, 0, -1, 1001, 1.5, "200", None])
def test_invalid_page_size_does_not_execute_a_query(limit):
    repo, cursor = repository()
    with pytest.raises((ValueError, TypeError)):
        repo.history_page(limit=limit)
    assert not cursor.calls


def test_invalid_record_uuid_is_refused_before_any_query():
    repo, cursor = repository()
    with pytest.raises(ValueError):
        repo.history_page("wyre", "structures", "x'; DROP TABLE audit.changes")
    assert not cursor.calls


def test_admin_cancelable_search_includes_eligible_changes_from_other_authors():
    repo, cursor = repository()
    repo.history_page(cancelable_only=True, admin_view=True, admin_user_id=ADMIN_ID)
    sql, _ = cursor.calls[-1]
    outer = sql[sql.rfind(") history"):]
    assert "in_engine" in outer and "already_undone" in outer
    assert "can_undo = TRUE" not in outer and "can_undo IS TRUE" not in outer


def test_admin_without_own_permission_excludes_own_rows_with_bound_verified_identity():
    repo, cursor = repository()
    repo.history_page(cancelable_only=True, admin_view=True, admin_user_id=ADMIN_ID,
                      admin_rollback_own=False)
    sql, params = cursor.calls[-1]
    assert ADMIN_ID in tuple(str(value) for value in params)
    assert ADMIN_ID not in sql
    assert "undo_author_id" in sql


def test_missing_admin_identity_cannot_enable_own_restricted_admin_view():
    repo, cursor = repository()
    with pytest.raises(ValueError):
        repo.history_page(cancelable_only=True, admin_view=True, admin_rollback_own=False)
    assert not cursor.calls


@pytest.mark.parametrize("cursor", [(), (STAMP,), (STAMP, ident(1), "extra"),
                                    (False, ident(1)), ("not-a-date", ident(1)),
                                    (STAMP, "not-a-uuid"), "opaque-invalid"])
def test_malformed_cursor_never_executes_sql(cursor):
    repo, database = repository()
    with pytest.raises(ValueError):
        repo.history_page(before=cursor)
    assert not database.calls


@pytest.mark.parametrize("field", ["user", "provenance", "column"])
@pytest.mark.parametrize("value", [None, True, 123, "x" * 501])
def test_invalid_search_value_never_executes_sql(field, value):
    repo, cursor = repository()
    with pytest.raises(ValueError):
        repo.history_page(**{field: value})
    assert not cursor.calls
