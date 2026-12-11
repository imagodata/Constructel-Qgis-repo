"""SQL réel, uniquement dans une base jetable vide explicitement désignée."""

import os

import pytest

from plugins.farois_audit_rollback.db.audit_repository import AuditRepository


@pytest.fixture(scope="module")
def history_db():
    dsn = os.environ.get("FAROIS_HISTORY_PAGINATION_TEST_DSN")
    if not dsn:
        pytest.skip("Base PostgreSQL jetable non demandée")
    psycopg2 = pytest.importorskip("psycopg2")
    conn = psycopg2.connect(dsn, connect_timeout=5)
    try:
        if conn.get_dsn_parameters()["dbname"] != "farois_history_page_test":
            pytest.fail("Cette recette exige la base jetable farois_history_page_test")
        with conn.cursor() as cur:
            cur.execute("SELECT to_regnamespace('audit')")
            if cur.fetchone()[0] is not None:
                pytest.fail("La base jetable doit être vide ; aucune donnée existante ne sera remplacée")
            cur.execute("""
                CREATE SCHEMA audit;
                CREATE TABLE audit.history_fixture (
                    change_id uuid PRIMARY KEY, changed_at timestamp,
                    schema_name text, table_name text, record_id uuid,
                    record_label text, operation text, changed_columns text[],
                    before_data jsonb, after_data jsonb, origin text, provenance text,
                    actor text, transaction_id uuid, author_id text,
                    already_undone boolean, visible boolean
                );
                INSERT INTO audit.history_fixture
                SELECT md5(n::text || 'change')::uuid,
                       CASE WHEN n >= 2045 THEN NULL ELSE
                           localtimestamp - (n / 25) * interval '1 second' END,
                       'wyre', CASE WHEN n % 9 = 0 THEN 'cables' ELSE 'structures' END,
                       md5(n::text || 'record')::uuid, 'Objet ' || n, 'UPDATE',
                       CASE WHEN n % 5 = 0 THEN ARRAY['status'] ELSE ARRAY['label'] END,
                       jsonb_build_object('label', 'before ' || n),
                       jsonb_build_object('label', 'after ' || n), 'DIRECT', 'MANUAL',
                       CASE WHEN n = 13 THEN 'private.user@example.test'
                            WHEN n = 1800 THEN 'late.user@example.test'
                            WHEN n = 1801 THEN 'percent%_!@example.test'
                            WHEN n = 1802 THEN 'percentAAZ@example.test'
                            WHEN n % 7 = 0 THEN 'other.user@example.test'
                            ELSE 'owner@example.test' END,
                       md5((n / 25)::text || 'transaction')::uuid,
                       CASE WHEN n % 7 = 0 THEN '22222222-2222-2222-2222-222222222222'
                            ELSE '11111111-1111-1111-1111-111111111111' END,
                       n % 17 = 0, n % 13 <> 0
                  FROM generate_series(0, 2048) n;
                CREATE INDEX ON audit.history_fixture(changed_at DESC NULLS LAST, change_id DESC);
                CREATE INDEX ON audit.history_fixture(transaction_id);
                CREATE VIEW audit.v_operator_changes_scoped WITH (security_barrier=true) AS
                    SELECT change_id, changed_at, schema_name, table_name, record_id,
                           record_label, operation, changed_columns, before_data, after_data,
                           origin, provenance, actor FROM audit.history_fixture WHERE visible;
                CREATE VIEW audit.v_undo_candidates WITH (security_barrier=true) AS
                    SELECT * FROM audit.history_fixture WHERE visible;
                CREATE FUNCTION audit.fn_undo_caller(OUT caller_id text, OUT is_admin boolean)
                    LANGUAGE sql STABLE AS $$SELECT '11111111-1111-1111-1111-111111111111'::text, false$$;
                CREATE FUNCTION audit.undo_window() RETURNS interval
                    LANGUAGE sql STABLE AS $$SELECT interval '7 days'$$;
                CREATE FUNCTION audit.current_plugin_permissions() RETURNS jsonb
                    LANGUAGE sql STABLE AS $$SELECT '{"history_access": true, "rollback_own": true}'::jsonb$$;
            """)
        yield conn
    finally:
        # Toutes les fixtures sont transactionnelles, aucun DROP de données.
        conn.rollback()
        conn.close()


def repository(conn, legacy=False):
    repo = AuditRepository(conn)
    repo.engine_available = legacy
    repo.engine_contract = "legacy_field" if legacy else "unsupported"
    return repo


def test_real_pages_cover_ties_null_dates_and_scope_without_duplicates(history_db):
    repo = repository(history_db)
    with history_db.cursor() as cur:
        cur.execute("SELECT change_id FROM audit.history_fixture WHERE visible "
                    "ORDER BY changed_at DESC NULLS LAST, change_id DESC")
        expected = [str(row[0]) for row in cur.fetchall()]
    actual, cursor, pages = [], None, 0
    while True:
        page = repo.history_page(before=cursor, limit=37)
        actual.extend(str(row["change_id"]) for row in page["items"])
        cursor = page["next_cursor"]
        pages += 1
        if cursor is None:
            break
        assert pages < 100
    assert pages > 40
    assert actual == expected
    assert len(actual) == len(set(actual))
    # La dernière page d'entrées sans date doit elle aussi pouvoir se poursuivre.
    with history_db.cursor() as cur:
        cur.execute("SELECT changed_at, change_id FROM audit.history_fixture "
                    "WHERE visible AND changed_at IS NOT NULL "
                    "ORDER BY changed_at ASC, change_id ASC LIMIT 1")
        last_dated = cur.fetchone()
    first_null = repo.history_page(before=last_dated, limit=2)
    assert len(first_null["items"]) == 2
    assert first_null["next_cursor"][0] is None
    rest_null = repo.history_page(before=first_null["next_cursor"], limit=2)
    assert len(rest_null["items"]) == 2 and rest_null["next_cursor"] is None
    assert all(row["changed_at"] is None for row in first_null["items"] + rest_null["items"])


@pytest.mark.parametrize("legacy", [False, True])
def test_real_user_search_reaches_older_pages_and_treats_wildcards_literally(history_db, legacy):
    repo = repository(history_db, legacy)
    assert not any(row["actor"] == "late.user@example.test" for row in repo.history_page()["items"])
    late = repo.history_page(user="LATE.USER", limit=5)
    assert [row["actor"] for row in late["items"]] == ["late.user@example.test"]
    literal = repo.history_page(user="percent%_!", limit=5)
    assert [row["actor"] for row in literal["items"]] == ["percent%_!@example.test"]
    assert literal["next_cursor"] is None


def test_real_filters_and_admin_display_keep_server_scope(history_db):
    repo = repository(history_db, True)
    repo.plugin_permissions_available = True
    own = repo.history_page("wyre", "structures", user="owner", provenance="manual",
                            column="label", cancelable_only=True, limit=73)
    assert own["items"]
    assert all(row["can_undo"] and row["cascade_count"] >= 0 for row in own["items"])
    assert all(row["table_name"] == "structures" and "label" in row["changed_columns"] for row in own["items"])
    admin = repo.history_page(cancelable_only=True, admin_view=True,
                              admin_user_id="11111111-1111-1111-1111-111111111111",
                              admin_rollback_own=False, limit=73)
    assert admin["items"]
    assert all(row["undo_author_id"] == "22222222-2222-2222-2222-222222222222"
               and not row["already_undone"] for row in admin["items"])
    hidden = repo.history_page(user="private.user", limit=10)
    assert hidden == {"items": [], "next_cursor": None}


@pytest.mark.parametrize("legacy", [False, True])
def test_real_revoked_history_permission_does_not_fall_back(history_db, legacy):
    repo = repository(history_db, legacy)
    repo.plugin_permissions_available = True
    with history_db.cursor() as cur:
        cur.execute("CREATE OR REPLACE FUNCTION audit.current_plugin_permissions() RETURNS jsonb "
                    "LANGUAGE sql STABLE AS $$SELECT '{\"history_access\": false}'::jsonb$$")
    try:
        assert repo.history_page(user="owner", limit=10) == {"items": [], "next_cursor": None}
    finally:
        with history_db.cursor() as cur:
            cur.execute("CREATE OR REPLACE FUNCTION audit.current_plugin_permissions() RETURNS jsonb "
                        "LANGUAGE sql STABLE AS $$SELECT "
                        "'{\"history_access\": true, \"rollback_own\": true}'::jsonb$$")
