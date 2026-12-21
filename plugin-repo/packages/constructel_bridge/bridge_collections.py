"""Contrôleur des collections Processing (Bridge 2.4, spec Collections § 6.3
à § 6.5) : instantané des collections, flux « Ajouter à la collection » /
« Mettre à jour », « Nouvelle collection », « Gérer les collections »
(réglages, membres, ressources, quitter, supprimer), messages traduits.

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
from . import bridge_publication
from .bridge_collections_model import (  # noqa: F401 - PublishForm, NewCollectionRequest réexportés
    UNCHANGED,
    ManageCallbacks,
    NewCollectionRequest,
    PublishForm,
    addable,
    collection_names,
    foreign_authors,
    is_widening,
    plan_empty,
    plan_settings,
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
    source_from_file,
)
from .bridge_resources_shared import shared_resource_id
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

    def manage(self, snapshot, selected_id, projets, qgis_projects, callbacks, parent=None):
        from .bridge_collections_manage import CollectionManageDialog

        return CollectionManageDialog(snapshot, selected_id, projets, qgis_projects, callbacks, parent)

    def choose_collection(self, collections, parent=None) -> Optional[str]:
        """2.4 (dock) : collection où ajouter une ressource déjà publiée, ou
        None (annulé)."""
        from qgis.PyQt.QtWidgets import QInputDialog

        from .bridge_collections_dialogs import collection_caption

        captions = [collection_caption(c) for c in collections]
        caption, ok = QInputDialog.getItem(parent, tr("res.add_to_title"), tr("coll.collection"), captions, 0, False)
        if not ok or caption not in captions:
            return None
        return collections[captions.index(caption)].id

    def pick_resource_file(self, parent=None) -> Optional[str]:
        """Fichier d'une ressource à mettre à jour (*.py *.model3), ou None."""
        from qgis.PyQt.QtWidgets import QFileDialog

        path, _filter = QFileDialog.getOpenFileName(parent, tr("coll.update_pick_title"), "",
                                                    tr("coll.update_pick_filter"))
        return str(path) if path else None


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
    if status == sql.STATUS_PRIVILEGE:
        # 2.5.4 : EXECUTE retiré par la base (publication suspendue, Farois mig 670)
        return tr("coll.publication_suspended")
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
        """Publication possible (connecté, base 629 avec les droits, et
        publication non suspendue : ``bridge_publication``)."""
        if bridge_publication.publication_suspended():
            return False
        view = self._session()
        return bool(view.connected and view.caps.publish)

    def readable(self) -> bool:
        """2.5.4 : collections lisibles (connecté, base 629, droits de lecture)."""
        view = self._session()
        return bool(view.connected and view.caps.read)

    def can_withdraw(self) -> bool:
        """2.5.4 : supprimer mes ressources, retirer, quitter : permis même
        publication suspendue (Farois mig 670 garde ces droits)."""
        view = self._session()
        caps = view.caps
        return bool(view.connected and (caps.withdraw or caps.manage or caps.publish))

    def can_manage(self) -> bool:
        """2.5.4 : dialogue « Gérer » ouvrable (gestion complète, ou retrait
        seul quand la publication est suspendue côté base)."""
        view = self._session()
        return bool(view.connected and (view.caps.manage or view.caps.withdraw))

    def eligible(self, provider_id: str, algorithm_name: str, path: Optional[str]) -> bool:
        if not self.available():
            return False
        return algorithm_eligible(provider_id, algorithm_name, self._session().catalogue_names or frozenset(),
                                  path, self._profile_dir)

    def choice(self, source: PublishSource) -> str:
        """« add » ou « update », sur l'instantané en mémoire (aucune requête)."""
        return publish_choice(source, self.snapshot, self.links)[0]

    def shared_resource(self, algorithm_name: str) -> Optional[str]:
        """2.4.2 : identifiant de la ressource partagée visible d'un algorithme
        ``constructel:r<uuid>_…``, ou None (instantané en mémoire, aucune requête)."""
        resource_id = shared_resource_id(algorithm_name)
        snapshot = self.snapshot
        if resource_id is None or snapshot is None or not self.can_withdraw():
            return None
        return resource_id if any(r.id == resource_id for r in snapshot.resources) else None

    def shared_collection(self, algorithm_name: str) -> Optional[str]:
        """2.4.2 (revue) : collection où l'algorithme ``constructel:r<uuid>_…``
        est rangé dans Processing (même règle que son groupe : première par
        nom, casse ignorée, puis id, parmi celles où l'item est opérant ou à
        moi), pour présélectionner « Gérer les collections Bridge… ».
        Instantané en mémoire, aucune requête ; None si inconnue."""
        resource_id = self.shared_resource(algorithm_name)
        snapshot = self.snapshot
        if resource_id is None or snapshot is None:
            return None
        shown = {i.collection_id for i in snapshot.items
                 if i.resource_id == resource_id and (i.operant or i.is_mine)}
        names = sorted(((c.name or "").casefold(), c.id) for c in snapshot.collections if c.id in shown)
        return names[0][1] if names else None

    def owned_resource(self, provider_id: str, algorithm_name: str,
                       source: Optional[PublishSource]) -> Optional[str]:
        """2.4.2 : identifiant de MA ressource publiée pour un algorithme de la
        boîte à outils (« Supprimer de Bridge… ») : sa copie partagée
        (``constructel:``) ou sa source déjà publiée (``script:`` / ``model:``),
        sinon None. Instantané en mémoire, aucune requête."""
        snapshot = self.snapshot
        if snapshot is None or not self.can_withdraw():
            return None
        if provider_id == "constructel":
            resource_id = shared_resource_id(algorithm_name)
            return resource_id if any(r.id == resource_id and r.is_owner for r in snapshot.resources) else None
        # 2.5.4 : pas ``eligible`` (faux si la publication est suspendue) :
        # supprimer MA ressource publiée depuis sa source reste permis
        if source is None or not algorithm_eligible(provider_id, algorithm_name,
                                                    self._session().catalogue_names or frozenset(),
                                                    source.path, self._profile_dir):
            return None
        choice, row = publish_choice(source, snapshot, self.links)
        return row.id if choice == "update" and row is not None else None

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

    def _suspended(self) -> bool:
        """2.5.4 : publication suspendue -> message clair, aucun dialogue,
        aucune requête."""
        if not bridge_publication.publication_suspended():
            return False
        self._log("Collections : publication et partage suspendus (bridge_publication.PUBLICATION_SUSPENDUE)")
        self._push("info", tr("coll.publication_suspended"))
        return True

    def _guard(self, withdraw: bool = False) -> bool:
        """Hors connexion, login partagé ou base sans 629 : aucun dialogue,
        aucune requête. *withdraw* (2.5.4) : geste de retrait, permis même
        publication suspendue ; sinon geste de publication ou de partage."""
        if not withdraw and self._suspended():
            return False
        view = self._session()
        if not view.connected:
            self._push("warning", tr("coll.offline"))
            return False
        if not view.nominative:
            self._push("info", tr("coll.nominative_required"))
            return False
        allowed = self.can_withdraw() if withdraw else view.caps.publish
        if not allowed:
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

    def publish(self, source: PublishSource, preselect: Optional[str] = None, target=None) -> bool:
        """*target* : ressource à mettre à jour d'office (« Mettre à jour… » du
        dialogue Gérer), quel que soit le nom du fichier choisi."""
        if not self._guard():
            return False
        snapshot = self.refresh()
        if target is not None:
            choice, existing = "update", target
        else:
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

    # -- gérer --------------------------------------------------------------------------------

    def _question(self, title: str, text: str) -> bool:
        """Oui / Non, bouton par défaut Non."""
        if self._ask is not None:
            return bool(self._ask(title, text))
        from qgis.PyQt.QtWidgets import QMessageBox

        buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        answer = QMessageBox.question(self._parent(), title, text, buttons, QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def _collection(self, collection_id: str) -> Optional[CollectionRow]:
        for c in (self.snapshot.collections if self.snapshot is not None else ()):
            if c.id == collection_id:
                return c
        return None

    def manage(self, collection_id: Optional[str] = None) -> bool:
        """Dialogue « Gérer les collections » (toutes les collections visibles,
        *collection_id* présélectionnée)."""
        if not self._guard(withdraw=True):
            return False
        view = self._session()
        if not self.can_manage():
            self._log("Collections : gestion indisponible (fonctions de la migration 629 sans droit EXECUTE)")
            return False
        snapshot = self.refresh()
        if snapshot is None:
            self._push("warning", tr("coll.err_read"))
            return False
        if not snapshot.collections and self._suspended():
            return False   # 2.5.4 : plus de création de collection depuis « Gérer »
        if not snapshot.collections:
            if not self._question(tr("coll.manage_title"), tr("coll.none_visible_ask")):
                return False
            created = self.new_collection(None)
            if created is None or self.snapshot is None or not self.snapshot.collections:
                return False
            collection_id, snapshot = created.id, self.snapshot
        qgis_projects = view.qgis_projects_editable
        if self._qgis_projects is not None:
            try:
                qgis_projects = tuple(self._qgis_projects())
            except Exception as exc:  # noqa: BLE001
                self._log(f"Collections : projets QGIS illisibles ({exc})")
        session = _ManageSession(self)
        dialog = self._dialogs.manage(snapshot, collection_id, view.projets, qgis_projects,
                                      session.callbacks(), self._parent())
        session.dialog = dialog
        if bridge_publication.publication_suspended():
            # 2.5.4 : dit pourquoi « Enregistrer » ne partage plus et « Mettre à jour » a disparu
            try:
                dialog.show_problem(tr("coll.publication_suspended"))
            except Exception as exc:  # noqa: BLE001
                self._log(f"Collections : avis de suspension non affiché ({exc})")
        dialog.exec()
        return True


    # -- actions sur une ressource (2.4, lot 4 ; 2.4.2 : sans dock) -----------------------------

    def update_resource(self, resource_id: str) -> None:
        """« Mettre à jour dans Bridge… » : fichier lié, sinon choix."""
        if self._guard():
            self.refresh()
            _ManageSession(self).update_resource(resource_id)

    def remove_item(self, collection_id: str, resource_id: str) -> None:
        if self._guard(withdraw=True):
            _ManageSession(self).remove_item(collection_id, resource_id)

    def acknowledge(self, collection_id: str, resource_id: str) -> None:
        if self._guard(withdraw=True):
            _ManageSession(self).acknowledge(collection_id, resource_id)

    def publish_file(self) -> bool:
        """« Publier un fichier… » (sous-menu Ressources Constructel) : choix
        d'un *.py / *.model3."""
        if not self._guard():
            return False
        path = self._dialogs.pick_resource_file(self._parent())
        if not path:
            return False
        source = source_from_file(path)
        if source is None:
            self._push("warning", tr("coll.err_source_unreadable"))
            return False
        return self.publish(source)

    def add_existing(self, resource_id: str) -> bool:
        """« Ajouter à la collection Bridge… » sur une ressource déjà publiée :
        ajout à une autre collection SANS republier (aucune nouvelle version,
        donc rien à réapprouver chez les lecteurs)."""
        if not self._guard():
            return False
        row = self._row(resource_id, refresh=True)
        if row is None:
            self._push("warning", tr("coll.err_resource_not_found"))
            return False
        snapshot = self.snapshot
        choices = [c for c in addable(snapshot.collections if snapshot is not None else ())
                   if c.id not in row.collection_ids]
        if not choices:
            if not self._question(tr("res.add_to_title"), tr("coll.none_visible_ask")):
                return False
            created = self.new_collection(None)
            if created is None:
                return False
            collection_id = created.id
        else:
            collection_id = self._dialogs.choose_collection(choices, self._parent())
            if not collection_id:
                return False
        conn = self._write_conn()
        if conn is None:
            return False
        outcome = self._store.item_add(conn, collection_id, resource_id, log=self._log)
        target = next((c.name for c in choices if c.id == collection_id), "")
        self.refresh()
        if outcome.status != sql.STATUS_OK:
            self._push("warning", outcome_message(outcome))
            return False
        if not target:
            target = next((c.name for c in (self.snapshot.collections if self.snapshot else ())
                           if c.id == collection_id), "")
        self._push("success", tr("res.added_to", name=row.name, collection=target))
        return True

    def delete_resource(self, resource_id: str) -> bool:
        """Supprime une de mes ressources (confirmation nommant ses
        collections) ; le lien local est oublié."""
        if not self._guard(withdraw=True):
            return False
        row = self._row(resource_id, refresh=True)
        if row is None:
            self._push("warning", tr("coll.err_resource_not_found"))
            return False
        names = collection_names(self.snapshot, resource_id)
        if names:
            text = tr("res.delete_confirm", name=row.name, collections=", ".join(names))
        else:
            text = tr("res.delete_confirm_private", name=row.name)
        if not self._question(tr("res.delete_title"), text):
            return False
        conn = self._write_conn()
        if conn is None:
            return False
        outcome = self._store.delete_resource(conn, resource_id, log=self._log)
        if outcome.status == sql.STATUS_OK and outcome.value is False:
            outcome = CollOutcome(sql.STATUS_GONE, hint=sql.HINT_NOT_FOUND)
        if outcome.status == sql.STATUS_OK:
            self.links.forget(resource_id)
        self.refresh()
        if outcome.status != sql.STATUS_OK:
            self._push("warning", outcome_message(outcome))
            return False
        self._push("success", tr("res.deleted", name=row.name))
        return True


def _shares(plan) -> bool:
    """2.5.4 : le plan publie ou partage-t-il (autre chose que retirer des membres) ?"""
    return bool(plan.update is not None or plan.share_project is not None or plan.qgis_project is not UNCHANGED
                or plan.contributors or plan.readers)


class _ManageSession:
    """Gestes du dialogue « Gérer » : écritures, confirmations, relecture."""

    def __init__(self, ctl: CollectionsController):
        self.ctl = ctl
        self.dialog = None
        self.members_before = {}

    def callbacks(self):
        return ManageCallbacks(save=self.save, delete=self.delete, leave=self.leave, remove_item=self.remove_item,
                               acknowledge=self.acknowledge, update_resource=self.update_resource,
                               members=self.members, search=self.ctl._search)

    def _problem(self, text: str) -> None:
        """Message écrit DANS le dialogue (le dialogue modal cache la barre) ;
        sans dialogue (actions du dock), la barre, jamais un message vide."""
        if self.dialog is None and not text:
            return
        if self.dialog is not None:
            try:
                self.dialog.show_problem(text)
                return
            except Exception:  # noqa: BLE001
                pass
        self.ctl._push("warning", text)

    def _reload(self, selected: Optional[str], keep_edits: bool = False) -> None:
        """Relecture (les auditeurs, dont le dock, sont notifiés) puis dialogue
        rechargé, même après un refus ; *keep_edits* : la saisie non
        enregistrée des réglages et des membres est gardée."""
        self.ctl.refresh()
        if self.dialog is not None:
            self.dialog.reload(self.ctl.snapshot, selected, keep_edits=keep_edits)

    def _conn(self):
        conn = self.ctl._conn()
        if conn is None:
            self._problem(tr("coll.offline"))
        return conn

    def members(self, collection_id: str) -> Optional[list]:
        ctl = self.ctl
        try:
            rows = ctl._db_read(lambda c: ctl._store.members_list(c, collection_id, log=ctl._log))
        except Exception as exc:  # noqa: BLE001
            ctl._log(f"Collections : membres de {collection_id} illisibles ({exc})")
            rows = None
        self.members_before[collection_id] = rows
        return rows

    def save(self, collection_id: str, form) -> None:
        ctl = self.ctl
        before = ctl._collection(collection_id)
        if before is None:
            self._problem(tr("coll.err_coll_not_found"))
            self._reload(collection_id)
            return
        members_before = self.members_before.get(collection_id)
        plan = plan_settings(before, members_before, form)
        if plan_empty(plan):
            return
        if bridge_publication.publication_suspended() and _shares(plan):
            # 2.5.4 : réglages, rattachement et ajout de membres = partage ; seuls
            # les retraits de membres restent permis. Rien n'est écrit, saisie gardée.
            self._problem(tr("coll.publication_suspended"))
            return
        if is_widening(before, members_before, plan):
            authors = foreign_authors(ctl.snapshot, collection_id, before.owner)
            if authors and not ctl._question(tr("coll.widen_title"),
                                             tr("coll.widen_confirm", authors=", ".join(authors))):
                return
        store = ctl._store
        steps = []
        if plan.update is not None:
            # en tête : les autres gestes incrémentent la version de la collection
            steps.append((store.update_collection, (collection_id, plan.update[0], plan.update[1], before.version)))
        if plan.share_project is not None:
            steps.append((store.set_share_project, (collection_id, plan.share_project)))
        if plan.qgis_project is not UNCHANGED:
            steps.append((store.set_qgis_project, (collection_id, plan.qgis_project)))
        if plan.remove:
            steps.append((store.members_remove, (collection_id, list(plan.remove))))
        for batch in plan.contributors:
            steps.append((store.members_set, (collection_id, list(batch), sql.ROLE_CONTRIBUTOR)))
        for batch in plan.readers:
            steps.append((store.members_set, (collection_id, list(batch), sql.ROLE_READER)))
        conn = self._conn()
        if conn is None:
            return
        result = store.apply_steps(conn, steps, log=ctl._log)
        if result.status == sql.STATUS_OK:
            name = plan.update[0] if plan.update is not None else before.name
            ctl._push("success", tr("coll.saved", name=name))
            self._reload(collection_id)
            self._problem(tr("coll.saved", name=name))
            return
        if result.status == sql.STATUS_CONFLICT:
            # modifiée ailleurs : état réel affiché, à relire avant de réessayer
            self._reload(collection_id)
            self._problem(outcome_message(result))
            return
        # refus : saisie gardée ; état et membres relus pour qu'un nouvel essai
        # ne rejoue que les étapes restantes
        self.members(collection_id)
        self._reload(collection_id, keep_edits=True)
        message = outcome_message(result)
        if isinstance(result.value, int) and result.value > 0:
            message = tr("coll.saved_partially") + " " + message
        self._problem(message)

    def _single(self, outcome: CollOutcome, selected: Optional[str], success: Optional[str] = None,
                keep_edits: bool = False) -> bool:
        ok = outcome.status == sql.STATUS_OK
        if ok and success:
            self.ctl._push("success", success)
        self._reload(selected, keep_edits=keep_edits)
        if not ok:
            self._problem(outcome_message(outcome))
        else:
            self._problem(success or "")
        return ok

    def delete(self, collection_id: str) -> None:
        ctl = self.ctl
        collection = ctl._collection(collection_id)
        name = collection.name if collection is not None else ""
        if not ctl._question(tr("coll.delete_title"), tr("coll.delete_confirm", name=name)):
            return
        conn = self._conn()
        if conn is None:
            return
        outcome = ctl._store.delete_collection(conn, collection_id, log=ctl._log)
        if outcome.status == sql.STATUS_OK and outcome.value is False:
            outcome = CollOutcome(sql.STATUS_GONE, hint=sql.HINT_COLL_NOT_FOUND)
        self._single(outcome, None, tr("coll.deleted", name=name))

    def leave(self, collection_id: str) -> None:
        ctl = self.ctl
        collection = ctl._collection(collection_id)
        name = collection.name if collection is not None else ""
        if not ctl._question(tr("coll.leave_title"), tr("coll.leave_confirm", name=name)):
            return
        conn = self._conn()
        if conn is None:
            return
        self._single(ctl._store.leave(conn, collection_id, log=ctl._log), None, tr("coll.left", name=name))

    def remove_item(self, collection_id: str, resource_id: str) -> None:
        ctl = self.ctl
        conn = self._conn()
        if conn is None:
            return
        self._single(ctl._store.item_remove(conn, collection_id, resource_id, log=ctl._log), collection_id,
                     keep_edits=True)

    def acknowledge(self, collection_id: str, resource_id: str) -> None:
        ctl = self.ctl
        conn = self._conn()
        if conn is None:
            return
        self._single(ctl._store.item_acknowledge(conn, collection_id, resource_id, log=ctl._log), collection_id,
                     keep_edits=True)

    def update_resource(self, resource_id: str) -> None:
        """Fichier lié s'il existe encore, sinon choix d'un fichier ; puis
        « Mettre à jour » de cette ressource."""
        ctl = self.ctl
        if bridge_publication.publication_suspended():
            self._problem(tr("coll.publication_suspended"))
            return
        row = ctl._row(resource_id)
        if row is None:
            self._problem(tr("coll.err_resource_not_found"))
            return
        path = ctl.links.path_of(resource_id)
        if not path or not os.path.isfile(path):
            path = ctl._dialogs.pick_resource_file(self.dialog if self.dialog is not None else ctl._parent())
            if not path:
                return
        source = source_from_file(path)
        if source is None:
            self._problem(tr("coll.err_source_unreadable"))
            return
        if source.kind != row.kind:
            self._problem(tr("coll.err_kind_fixed"))
            return
        selected = self.dialog.selected_id() if self.dialog is not None else None
        ctl.publish(source, target=row)
        if self.dialog is not None:
            self.dialog.reload(ctl.snapshot, selected, keep_edits=True)
