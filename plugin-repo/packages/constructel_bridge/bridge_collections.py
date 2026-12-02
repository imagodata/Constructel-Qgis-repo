"""Contrôleur des collections Processing (Bridge 2.4, spec Collections § 6.3,
§ 6.4) : instantané des collections, flux « Ajouter à la collection » /
« Mettre à jour », « Nouvelle collection », messages traduits.

Appelé par les accroches de la boîte à outils et de l'Explorateur. Lectures
par ``db_read`` (fil de l'interface, reconnexion et relecture une fois) ;
écritures par ``conn()`` (connexion nominative, None en login partagé).
Jamais un refus brut : tout passe par ``outcome_message``.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from . import bridge_collections_sql as sql
from . import bridge_collections_store
from .bridge_collections_model import (  # noqa: F401 - PublishForm, NewCollectionRequest réexportés
    NewCollectionRequest,
    PublishForm,
    addable,
    collection_names,
    publish_choice,
)
from .bridge_collections_store import CollOutcome, CollectionRow, SaveRequest
from .bridge_resources_publish import (
    MAIN_FILE,
    MAX_ATTACHMENTS,
    LinkStore,
    PublishSource,
    algorithm_eligible,
    attachment_paths,
    attachments_problem,
    default_name,
    main_file_problem,
    read_limited,
)
from .i18n import tr

BAR_TITLE = "Constructel Bridge"
CHOICE_RENAME = "rename"
CHOICE_OVERWRITE = "overwrite"


@dataclass(frozen=True)
class SessionView:
    connected: bool
    nominative: bool
    caps: sql.CollectionCaps
    projets: tuple
    qgis_projects_editable: tuple
    catalogue_names: frozenset


def _accepted(code) -> bool:
    try:
        return int(code) == 1
    except Exception:  # noqa: BLE001
        return bool(code)


class Dialogs:
    """Fabriques des dialogues (injectables dans les tests)."""

    def add(self, title_name, mode, collections, present_in, initial, pick_files, new_collection, parent=None):
        from .bridge_collections_dialogs import AddToCollectionDialog

        return AddToCollectionDialog(title_name, mode, collections, present_in, initial, pick_files,
                                     new_collection, parent)

    def new(self, projets, qgis_projects, search, parent=None):
        from .bridge_collections_dialogs import NewCollectionDialog

        return NewCollectionDialog(projets, qgis_projects, search, parent)

    def conflict(self, name, creating, detail, parent=None):
        from .bridge_collections_dialogs import PublishConflictDialog

        return PublishConflictDialog(name, creating, detail, parent)

    def pick_files(self, parent=None):
        from .bridge_collections_dialogs import pick_attachment_files

        return pick_attachment_files(parent)


def outcome_message(outcome: CollOutcome) -> str:
    """Message traduit d'un refus (K11 : un appel tr littéral par cas) ; le
    texte du serveur n'est JAMAIS montré (il est au journal)."""
    status, hint = outcome.status, outcome.hint
    if status == sql.STATUS_CONFLICT:
        return tr("coll.err_conflict")
    if status == sql.STATUS_NAME_TAKEN:
        return tr("coll.err_name_taken")
    if status in (sql.STATUS_GONE, sql.STATUS_MISSING):
        if hint == sql.HINT_COLL_NOT_FOUND:
            return tr("coll.err_coll_not_found")
        if hint == sql.HINT_NOT_FOUND:
            return tr("coll.err_resource_not_found")
        return tr("coll.err_gone")
    if status == sql.STATUS_DENIED:
        if hint == sql.HINT_COLL_NOT_OWNER:
            return tr("coll.err_coll_not_owner")
        if hint == sql.HINT_NOT_OWNER:
            return tr("coll.err_not_owner")
        return tr("coll.err_denied")
    if status == sql.STATUS_NOT_CONTRIBUTOR:
        return tr("coll.err_not_contributor")
    if status == sql.STATUS_PROJET_DENIED:
        return tr("coll.err_projet_denied")
    if status == sql.STATUS_QGIS_DENIED:
        return tr("coll.err_qgis_denied")
    if status == sql.STATUS_INELIGIBLE:
        return tr("coll.err_ineligible", count=outcome.count if outcome.count is not None else "?")
    if status == sql.STATUS_SUCCESSOR_INELIGIBLE:
        return tr("coll.err_successor_ineligible")
    if status == sql.STATUS_INVALID:
        if hint == sql.HINT_BAD_PATH:
            return tr("coll.err_bad_path")
        if hint == sql.HINT_BAD_CONTENT:
            return tr("coll.err_bad_content")
        if hint == sql.HINT_KIND_FIXED:
            return tr("coll.err_kind_fixed")
        if hint == sql.HINT_NOT_ATTACHED:
            return tr("coll.err_not_attached")
        if hint == sql.HINT_BAD_NAME:
            return tr("coll.err_bad_name")
        if hint == sql.HINT_BAD_KIND:
            return tr("coll.err_bad_kind")
        if hint == sql.HINT_PROJET_FIXED:
            return tr("coll.err_projet_fixed")
        return tr("coll.err_invalid")
    if status == sql.STATUS_TOO_LARGE:
        if hint == sql.HINT_TOO_MANY_FILES:
            return tr("coll.err_too_many_files")
        return tr("coll.err_too_large")
    if status == sql.STATUS_NOMINATIVE:
        return tr("coll.nominative_required")
    return tr("coll.err_error")


def _main_problem_text(problem: str) -> str:
    if problem == "empty":
        return tr("coll.err_main_empty")
    if problem == "too_large":
        return tr("coll.err_main_too_large")
    if problem == "not_utf8":
        return tr("coll.err_main_not_utf8")
    if problem == "not_model":
        return tr("coll.err_main_not_model")
    return tr("coll.err_main_unreadable")


def _attachment_problem_text(key: str, path: str) -> str:
    if key == "too_many":
        return tr("coll.err_att_too_many", count=MAX_ATTACHMENTS)
    if key == "bad_path":
        return tr("coll.err_att_bad_path", path=path)
    if key == "too_large":
        return tr("coll.err_att_too_large", path=path)
    if key == "duplicate":
        return tr("coll.err_att_duplicate", path=path)
    if key == "file_dir_clash":
        return tr("coll.err_att_clash", path=path)
    return tr("coll.err_att_unreadable", path=path)


def _step_text(step: str) -> str:
    if step == "contributors":
        return tr("coll.step_contributors")
    if step == "readers":
        return tr("coll.step_readers")
    return tr("coll.step_qgis")


class CollectionsController:
    def __init__(self, conn: Callable[[], object], db_read: Callable, session: Callable[[], SessionView],
                 profile_dir: str, parent: Callable[[], object], bar: Callable[[], object],
                 log: Callable[[str], None], dialogs: Optional[Dialogs] = None, store=bridge_collections_store,
                 ask: Optional[Callable[[str, str], bool]] = None, search: Optional[Callable] = None,
                 qgis_projects: Optional[Callable[[], tuple]] = None):
        self._conn = conn
        self._db_read = db_read
        self._session = session
        self._profile_dir = str(profile_dir or "")
        self._parent = parent
        self._bar = bar
        self._log = log
        self._dialogs = dialogs if dialogs is not None else Dialogs()
        self._store = store
        self._ask = ask
        self._search = search or (lambda *_a: [])
        self._qgis_projects = qgis_projects
        self._listeners: list = []
        self.snapshot = None
        self.links = LinkStore(Path(self._profile_dir) / "constructel_bridge" / "resources" / "links.json")

    # -- état ---------------------------------------------------------------------------------

    def add_listener(self, callback: Callable[[], None]) -> None:
        self._listeners.append(callback)

    def _notify(self) -> None:
        for callback in list(self._listeners):
            try:
                callback()
            except Exception as exc:  # noqa: BLE001 - un auditeur ne casse rien
                self._log(f"Collections : auditeur en échec ({exc})")

    def refresh(self):
        """Relit collections, items et ressources visibles ; rien en login
        partagé, hors connexion ou sur une base sans 629."""
        view = self._session()
        if not (view.connected and view.nominative and view.caps.read):
            self.snapshot = None
            return None
        try:
            snapshot = self._db_read(lambda c: self._store.read_snapshot(c, log=self._log))
        except Exception as exc:  # noqa: BLE001 - jamais bloquant
            self._log(f"Collections : lecture impossible ({exc})")
            snapshot = None
        if snapshot is not None:
            self.snapshot = snapshot
            self._notify()
        return snapshot

    def available(self) -> bool:
        view = self._session()
        return bool(view.connected and view.caps.publish)

    def eligible(self, provider_id: str, algorithm_name: str, path: Optional[str]) -> bool:
        if not self.available():
            return False
        return algorithm_eligible(provider_id, algorithm_name, self._session().catalogue_names or frozenset(),
                                  path, self._profile_dir)

    def choice(self, source: PublishSource) -> str:
        """« add » ou « update », sur l'instantané en mémoire (aucune requête)."""
        return publish_choice(source, self.snapshot, self.links)[0]

    # -- messages -----------------------------------------------------------------------------

    def _push(self, level: str, text: str) -> None:
        try:
            bar = self._bar()
            if level == "info":
                bar.pushInfo(BAR_TITLE, text)
            elif level == "success":
                bar.pushSuccess(BAR_TITLE, text)
            else:
                bar.pushWarning(BAR_TITLE, text)
        except Exception as exc:  # noqa: BLE001
            self._log(f"Collections : message non affiché ({exc}) : {text}")

    def _guard(self) -> bool:
        """Hors connexion, login partagé ou base sans 629 : aucun dialogue,
        aucune requête."""
        view = self._session()
        if not view.connected:
            self._push("warning", tr("coll.offline"))
            return False
        if not view.nominative:
            self._push("info", tr("coll.nominative_required"))
            return False
        if not view.caps.publish:
            self._log("Collections : base sans les fonctions de la migration 629 (ou sans droit EXECUTE)")
            return False
        return True

    def _write_conn(self):
        conn = self._conn()
        if conn is None:
            self._push("warning", tr("coll.offline"))
        return conn

    # -- publier ------------------------------------------------------------------------------

    def _initial_attachments(self, source: PublishSource) -> tuple:
        if not source.path:
            return ()
        link = self.links.get(source.path)
        if link is None:
            return ()
        base = os.path.dirname(os.path.abspath(source.path))
        found = []
        for rel in link.attachments:
            absolute = os.path.join(base, *rel.split("/"))
            if os.path.isfile(absolute):
                found.append(absolute)
        return tuple(found)

    def _build_request(self, source: PublishSource, form, existing, creating: bool):
        """(SaveRequest, chemins relatifs des joints) ou (None, message)."""
        content = source.content if source.content is not None else read_limited(source.path or "")
        if content is None:
            return None, tr("coll.err_main_unreadable")
        problem = main_file_problem(source.kind, content)
        if problem:
            return None, _main_problem_text(problem)
        pairs = attachment_paths(source.path, form.attachments)
        sizes = []
        for _rel, absolute in pairs:
            try:
                sizes.append(os.stat(absolute).st_size)
            except OSError:
                return None, _attachment_problem_text("unreadable", os.path.basename(absolute))
        key, path = attachments_problem(pairs, sizes)
        if key:
            return None, _attachment_problem_text(key, path)
        files = []
        for rel, absolute in pairs:
            data = read_limited(absolute)
            if data is None:
                return None, _attachment_problem_text("unreadable", rel)
            files.append((rel, data))
        request = SaveRequest(
            resource_id=None if creating else existing.id,
            name=form.name, kind=source.kind, content=content,
            description=form.description or None, files=tuple(files),
            expected_version=None if creating else existing.version,
            collection_id=form.collection_id)
        return request, [rel for rel, _data in files]

    def _current_version(self, resource_id: str) -> Optional[int]:
        snapshot = self.refresh()
        for row in (snapshot.resources if snapshot is not None else ()):
            if row.id == resource_id:
                return row.version
        return None

    def _keep_remote(self, request: SaveRequest, row, keep_description: bool,
                     keep_files: bool = True) -> Optional[SaveRequest]:
        """Mise à jour d'une ressource publiée ailleurs : la base remplace les
        joints en bloc. Sans joint saisi ni lien local, les joints déjà publiés
        sont relus et renvoyés ; sans description saisie (*keep_description*),
        la description publiée est gardée. None si les joints sont illisibles."""
        description = request.description
        if keep_description and not description and row is not None and row.description:
            description = row.description
        files = request.files
        if keep_files and not files and row is not None and row.file_count > 0:
            try:
                fetched = self._db_read(lambda c: self._store.fetch_resource(c, row.id, log=self._log))
            except Exception as exc:  # noqa: BLE001
                self._log(f"Collections : joints de {row.id} illisibles ({exc})")
                fetched = None
            if fetched is None:
                return None
            files = tuple(sorted((path, data) for path, data in fetched.files if path not in MAIN_FILE.values()))
        return SaveRequest(request.resource_id, request.name, request.kind, request.content, description, files,
                           request.expected_version, request.collection_id)

    def _row(self, resource_id: str, refresh: bool = False):
        snapshot = (self.refresh() or self.snapshot) if refresh else self.snapshot
        for row in (snapshot.resources if snapshot is not None else ()):
            if row.id == resource_id:
                return row
        return None

    def publish(self, source: PublishSource, preselect: Optional[str] = None) -> bool:
        if not self._guard():
            return False
        snapshot = self.refresh()
        choice, existing = publish_choice(source, snapshot, self.links)
        collections = addable(snapshot.collections) if snapshot is not None else []
        if choice == "update":
            collections = [c for c in collections if c.id not in existing.collection_ids]
            present = tuple(collection_names(snapshot, existing.id))
            initial = PublishForm(preselect, existing.name, existing.description or "",
                                  self._initial_attachments(source))
        else:
            present = ()
            initial = PublishForm(preselect, default_name(source), "", self._initial_attachments(source))
        dialog = self._dialogs.add(source.display_name, choice, collections, present, initial,
                                   lambda: self._dialogs.pick_files(self._parent()),
                                   lambda: self.new_collection(None), self._parent())
        creating = choice != "update"
        while True:
            if not _accepted(dialog.exec()):
                return False
            form = dialog.form()
            request, extra = self._build_request(source, form, existing, creating)
            if request is None:
                dialog.show_problem(extra)
                continue
            keep_files = not initial.attachments
            if not creating and keep_files:
                request = self._keep_remote(request, existing, keep_description=False)
                if request is None:
                    dialog.show_problem(tr("coll.err_remote_unreadable"))
                    continue
            result = self._save_with_conflicts(dialog, request, creating, keep_files)
            if result == "cancel":
                return False
            if result == "remote_unreadable":
                dialog.show_problem(tr("coll.err_remote_unreadable"))
                continue
            if result == "rename":
                creating = True       # « autre nom » : nouvelle ressource
                dialog.show_problem(tr("coll.choose_other_name"))
                continue
            if isinstance(result, CollOutcome) and result.status == sql.STATUS_OK:
                self._on_published(source, request, result, extra, creating)
                return True
            dialog.show_problem(outcome_message(result))

    def _save_with_conflicts(self, dialog, request: SaveRequest, creating: bool, keep_files: bool = True):
        """Enregistre ; nom pris (création) ou version changée (mise à jour) :
        dialogue de conflit. Rend un CollOutcome, « rename » ou « cancel »."""
        while True:
            conn = self._write_conn()
            if conn is None:
                return CollOutcome(sql.STATUS_ERROR)
            outcome = self._store.save_resource(conn, request, log=self._log)
            if outcome.status == sql.STATUS_NAME_TAKEN and request.resource_id is None and outcome.value:
                choice = self._conflict(request.name, True)
                if choice == CHOICE_OVERWRITE:
                    resource_id, version = outcome.value
                    request = SaveRequest(resource_id, request.name, request.kind, request.content,
                                          request.description, request.files, version, request.collection_id)
                    # publiée depuis un autre poste : description et joints gardés
                    kept = self._keep_remote(request, self._row(resource_id, refresh=True),
                                             keep_description=True, keep_files=keep_files)
                    if kept is None:
                        return "remote_unreadable"
                    request = kept
                    continue
                return choice
            if outcome.status == sql.STATUS_CONFLICT and request.resource_id is not None:
                choice = self._conflict(request.name, False)
                if choice == CHOICE_OVERWRITE:
                    version = self._current_version(request.resource_id)
                    if version is None:
                        return CollOutcome(sql.STATUS_GONE, hint=sql.HINT_NOT_FOUND)
                    request = SaveRequest(request.resource_id, request.name, request.kind, request.content,
                                          request.description, request.files, version, request.collection_id)
                    continue
                return choice
            return outcome

    def _conflict(self, name: str, creating: bool) -> str:
        dialog = self._dialogs.conflict(name, creating, "", self._parent())
        dialog.exec()
        choice = dialog.choice()
        return choice if choice in (CHOICE_OVERWRITE, CHOICE_RENAME) else "cancel"

    def _on_published(self, source: PublishSource, request: SaveRequest, outcome: CollOutcome,
                      rel_paths, creating: bool) -> None:
        resource_id = outcome.value[0] if outcome.value else request.resource_id
        if source.path and resource_id:
            self.links.record(source.path, resource_id, tuple(rel_paths))
        before = self.snapshot
        snapshot = self.refresh() or before
        collection = None
        for c in (snapshot.collections if snapshot is not None else ()):
            if c.id == request.collection_id:
                collection = c.name
        if request.expected_version is None and collection is not None:
            self._push("success", tr("coll.published", name=request.name, collection=collection))
        elif collection is not None:
            self._push("success", tr("coll.updated_added", name=request.name, collection=collection))
        else:
            self._push("success", tr("coll.updated", name=request.name))

    # -- nouvelle collection ------------------------------------------------------------------

    def new_collection(self, source: Optional[PublishSource] = None) -> Optional[CollectionRow]:
        if not self._guard():
            return None
        view = self._session()
        qgis_projects = view.qgis_projects_editable
        if self._qgis_projects is not None:
            try:
                qgis_projects = tuple(self._qgis_projects())
            except Exception as exc:  # noqa: BLE001
                self._log(f"Collections : projets QGIS illisibles ({exc})")
        dialog = self._dialogs.new(view.projets, qgis_projects, self._search, self._parent())
        while True:
            if not _accepted(dialog.exec()):
                return None
            request = dialog.request()
            conn = self._write_conn()
            if conn is None:
                return None
            outcome = self._store.create_collection(conn, request.name, request.description,
                                                    request.projet_id, request.share_project, log=self._log)
            if outcome.status == sql.STATUS_OK:
                break
            if outcome.status == sql.STATUS_NAME_TAKEN:
                dialog.show_problem(tr("coll.err_collection_name_taken"))
            else:
                dialog.show_problem(outcome_message(outcome))
        collection_id, version = outcome.value
        steps, labels = [], []
        for role, logins, label in ((sql.ROLE_CONTRIBUTOR, request.contributors, "contributors"),
                                    (sql.ROLE_READER, request.readers, "readers")):
            logins = list(logins)
            for start in range(0, len(logins), sql.MAX_LOGINS_PER_CALL):
                steps.append((self._store.members_set,
                              (collection_id, logins[start:start + sql.MAX_LOGINS_PER_CALL], role)))
                labels.append(label)
        if request.qgis_project:
            steps.append((self._store.set_qgis_project, (collection_id, request.qgis_project)))
            labels.append("qgis")
        if steps:
            result = self._store.apply_steps(conn, steps, log=self._log)
            if result.status != sql.STATUS_OK:
                failed = labels[result.value] if isinstance(result.value, int) and result.value < len(labels) else ""
                self._push("warning", tr("coll.created_partially", step=_step_text(failed)) + " "
                           + outcome_message(result))
        snapshot = self.refresh()
        created = None
        for c in (snapshot.collections if snapshot is not None else ()):
            if c.id == collection_id:
                created = c
        if created is None:
            created = CollectionRow(collection_id, request.name, request.description, "", None, request.projet_id,
                                    None, None, request.share_project, request.qgis_project, int(version or 1),
                                    sql.ROLE_OWNER, True, len(request.readers), len(request.contributors), 0, "")
        if source is not None:
            self.publish(source, preselect=collection_id)
        return created
