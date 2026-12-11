"""Dockable QGIS UI with selectable source layer and automatic refresh."""

import json
from dataclasses import replace
from weakref import ref

try:
    from qgis.PyQt.QtWidgets import (
        QDockWidget,
        QWidget,
        QVBoxLayout,
        QHBoxLayout,
        QLineEdit,
        QPushButton,
        QCheckBox,
        QTableWidget,
        QTableWidgetItem,
        QMessageBox,
        QComboBox,
        QLabel,
        QGroupBox,
        QGridLayout,
        QSizePolicy,
        QMenu,
    )
    from qgis.PyQt.QtCore import QTimer, Qt, pyqtSignal, QSize, QItemSelectionModel
    from qgis.PyQt import sip
    from qgis.core import QgsProject

    QGIS_AVAILABLE = True
except ImportError:
    QGIS_AVAILABLE = False
from .history_model import HistoryModel, HistoryEntry
from .rollback_actions import action_states, disabled_action_text, transaction_uuid
from .login_dialog import ask_credentials, bridge_email
from .change_details import columns_label, summary_text, show_change_details
from ..api.farois_client import (
    REASON_MAX_LENGTH,
    FaroisApiUnavailable,
    FaroisConflict,
    FaroisNotAuthenticated,
    undo_had_effect,
)
from ..api.bridge_session import BridgeSessionSync
from ..db.qgis_connection import (
    repository_for_layer, selected_context, layer_context, capture_connection_context,
    bind_repository_session,
)
from .history_loader import submit_history_page
from .lifecycle import SignalScope, live_ui
from .feature_navigation import (
    find_history_feature,
    matching_layers,
    navigation_target,
    pending_edit_layer,
    resolve_history_features,
)

SESSION_EXPIRED = "Farois : session expirée — reconnectez-vous (clic droit)"
API_UNREACHABLE = "Farois : API injoignable — connexion automatique impossible"
# Issues de auto_connect_farois() ; None : rien à faire (pas de session mémorisée…).
AUTO_CONNECTED, AUTO_EXPIRED, AUTO_NOT_ADMIN = "connected", "expired", "not_admin"
AUTO_UNREACHABLE, AUTO_FAILED = "unreachable", "failed"
# Jeton gardé après un échec passager : une nouvelle tentative a un sens.
AUTO_CONNECT_RETRY = frozenset({AUTO_UNREACHABLE, AUTO_FAILED})
# Motif transmis à l'audit : l'annulation ne demande plus de saisie.
AUTO_REASON = "Annulation depuis QGIS (plugin historique)"

if QGIS_AVAILABLE:

    class FaroisAuditDock(QDockWidget):
        actionsChanged = pyqtSignal()
        HEADERS = [
            "Date",
            "Utilisateur",
            "Table",
            "Identifiant",
            "Libellé",
            "Opération",
            "Colonnes",
            "Avant → après",
            "Provenance",
            "Statut",
            "Transaction",
        ]

        def __init__(self, iface, parent=None, api=None, store=None):
            super().__init__(
                "Farois — Historique et rollback", parent or iface.mainWindow()
            )
            self.iface, self.repository, self.model = iface, None, HistoryModel()
            self.api = api
            self.store = store  # session mémorisée (« Se souvenir de moi »)
            self._api_notice = None  # bandeau d'un échec de connexion automatique
            self._bridge_sync = BridgeSessionSync(self)
            self.destroyed.connect(self._bridge_sync.dispose)
            self._signals = SignalScope(sip.isdeleted)
            self.destroyed.connect(self._signals.dispose)
            self._source_layer = None
            self._last_context = None
            self._loaded_source_key = None
            self._loaded_history_scope = None
            self._loaded_repository = None
            self._loaded_auth_key = None
            self._loading = False
            self._undo_in_progress = False
            self._navigation_in_progress = False
            self._context_menu_open = False
            self._repository_key = None
            self._history_generation = 0
            self._page_request_serial = 0
            self._history_task = None
            self._active_history_request = None
            self._history_query = None
            self._next_cursor = None
            self._pages_loaded = 0
            self._history_rows_seen = 0
            self._server_filtered = False
            self._history_read_error = None
            self._cache_rows = self._history_cache_rows()
            root = QWidget()
            main = QVBoxLayout(root)
            self.api_label = QLabel()
            self.api_label.setWordWrap(True)
            main.addWidget(self.api_label)
            self.api_connect = QPushButton("Se connecter à Farois…")
            self.api_connect.setToolTip(
                "Connectez-vous avec votre compte Farois autorisé pour annuler "
                "les changements des autres utilisateurs. La connexion Bridge est distincte."
            )
            self.api_connect.clicked.connect(self._api_connection_clicked)
            main.addWidget(self.api_connect)
            source_box = QGroupBox("Objet source")
            source_layout = QVBoxLayout(source_box)
            source_row = QHBoxLayout()
            source_row.addWidget(QLabel("Couche :"))
            self.layer_combo = QComboBox()
            self.layer_combo.setMinimumWidth(0)
            self.layer_combo.setMinimumContentsLength(12)
            self.layer_combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            self.layer_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self.layer_combo.currentIndexChanged.connect(self._on_layer_choice)
            source_row.addWidget(self.layer_combo, 1)
            self.context_label = QLabel("Aucune sélection")
            self.context_label.setWordWrap(True)
            source_layout.addLayout(source_row)
            self.history_scope = QComboBox()
            self.history_scope.addItem("Couche source — récent", "layer")
            self.history_scope.addItem("Objet sélectionné", "object")
            self.history_scope.addItem("Tous les changements visibles", "visible")
            self.history_scope.setMinimumContentsLength(12)
            self.history_scope.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            source_layout.addWidget(self.history_scope)
            source_layout.addWidget(self.context_label)
            main.addWidget(source_box)

            filter_box = QGroupBox("Filtres d'historique")
            filters = QGridLayout(filter_box)
            self.user, self.provenance, self.column = (
                QLineEdit(),
                QLineEdit(),
                QLineEdit(),
            )
            self.user.setPlaceholderText("Rechercher un utilisateur / e-mail dans tout l’historique")
            self.provenance.setPlaceholderText("Provenance")
            self.column.setPlaceholderText("Colonne")
            self.cancelable = QCheckBox("Annulables uniquement")
            for index, widget in enumerate(
                (self.user, self.provenance, self.column, self.cancelable)
            ):
                filters.addWidget(widget, index // 2, index % 2)
            main.addWidget(filter_box)
            self.table = QTableWidget(0, len(self.HEADERS))
            self.table.setHorizontalHeaderLabels(self.HEADERS)
            self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            self.table.setAlternatingRowColors(True)
            self.table.setMinimumWidth(0)
            self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            self.table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
            self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            self.table.customContextMenuRequested.connect(self._history_context_menu)
            self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            self.table.itemSelectionChanged.connect(self._update_actions)
            self.table.cellDoubleClicked.connect(self.identify_history_object)
            main.addWidget(self.table, 1)
            self.more_history = QPushButton("Charger davantage")
            self.more_history.setEnabled(False)
            self.more_history.clicked.connect(self.load_more_history)
            main.addWidget(self.more_history)
            self.table.verticalScrollBar().valueChanged.connect(self._history_scroll_changed)

            self.navigation_label = QLabel(
                "Clic droit sur l’historique : identifier, zoomer, sélectionner."
            )
            self.navigation_label.setWordWrap(True)
            main.addWidget(self.navigation_label)
            self.auto_refresh = QCheckBox("Actualiser toutes les 5 s")
            self.auto_refresh.setChecked(False)
            self.auto_refresh.setToolTip(
                "Recharge la première page toutes les cinq secondes si vous activez cette option. "
                "Suspendu pendant un chargement et après le chargement de plusieurs pages."
            )
            main.addWidget(self.auto_refresh)
            self.connection_label = QLabel(
                "Connexion : en attente de la couche source."
            )
            self.connection_label.setWordWrap(True)
            main.addWidget(self.connection_label)
            self.setWidget(root)
            self.setMinimumWidth(320)

            self.history_scope.currentIndexChanged.connect(self._history_scope_changed)
            self.search_timer = QTimer(self)
            self.search_timer.setSingleShot(True)
            self.search_timer.setInterval(350)
            self._signals.connect(self.search_timer.timeout, self._filters_changed, self.search_timer)
            for edit in (self.user, self.provenance, self.column):
                edit.textChanged.connect(self._schedule_filters_changed)
            self.cancelable.stateChanged.connect(self._filters_changed)

            self.refresh_timer = QTimer(self)
            self.refresh_timer.setInterval(5000)
            self._signals.connect(
                self.refresh_timer.timeout, self._auto_refresh, self.refresh_timer
            )
            self._signals.connect(
                self.auto_refresh.toggled, self._periodic_refresh_changed, self.auto_refresh
            )
            self.bridge_timer = QTimer(self)
            self.bridge_timer.setInterval(1000)
            self._signals.connect(self.bridge_timer.timeout, self._bridge_sync.poll, self.bridge_timer)
            self.bridge_timer.start()
            self._connect_project_signals()
            self._populate_layers()
            self._update_actions()
            self._render_api_status()
            self._bridge_sync.poll()

        def sizeHint(self):
            return QSize(460, 600)

        def is_usable(self):
            if self._signals.disposed or sip.isdeleted(self):
                return False
            return all(
                not sip.isdeleted(widget)
                for widget in (
                    self.layer_combo,
                    self.table,
                    self.context_label,
                    self.connection_label,
                    self.history_scope,
                    self.navigation_label,
                )
            )

        def _connect_project_signals(self):
            self._signals.connect(
                self.iface.currentLayerChanged,
                self._on_active_layer_changed,
                self.iface,
            )
            project = QgsProject.instance()
            self._signals.connect(
                project.layersAdded, self._project_layers_changed, project
            )
            self._signals.connect(
                project.layersRemoved, self._project_layers_changed, project
            )
            self._signals.connect(
                project.cleared, self._project_layers_changed, project
            )

        @live_ui
        def _project_layers_changed(self, *args):
            self._populate_layers()

        @live_ui
        def _populate_layers(self):
            current_id = self.layer_combo.currentData()
            self.layer_combo.blockSignals(True)
            self.layer_combo.clear()
            self.layer_combo.addItem("Couche active", None)
            for layer in QgsProject.instance().mapLayers().values():
                if sip.isdeleted(layer):
                    continue
                if (
                    layer.type() == 0
                    and layer.dataProvider().name().lower() == "postgres"
                ):
                    self.layer_combo.addItem(layer.name(), layer.id())
            index = self.layer_combo.findData(current_id)
            self.layer_combo.setCurrentIndex(index if index >= 0 else 0)
            self.layer_combo.blockSignals(False)
            self._resolve_source_layer()
            self.refresh_context(auto=True)

        @live_ui
        def _resolve_source_layer(self):
            chosen_id = self.layer_combo.currentData()
            self._source_layer = (
                QgsProject.instance().mapLayer(chosen_id)
                if chosen_id
                else self.iface.activeLayer()
            )
            if self._source_layer is not None and sip.isdeleted(self._source_layer):
                self._source_layer = None
            return self._source_layer

        @live_ui
        def _on_layer_choice(self, index):
            self._resolve_source_layer()
            self.refresh_context(auto=True)

        @live_ui
        def _on_active_layer_changed(self, layer):
            if self.layer_combo.currentIndex() == 0:
                self._source_layer = layer
                self.refresh_context(auto=True)

        @live_ui
        def _on_selection_changed(self, *args):
            # Recent/visible history is independent of the map selection.
            self.refresh_context(auto=self._history_mode() == "object")

        @live_ui
        def refresh_context(self, auto=False, force_reload=False):
            if self._navigation_in_progress or self._context_menu_open:
                return
            layer = self._resolve_source_layer()
            self._wire_selection_signal(layer)
            if layer is None:
                self.context_label.setText("Aucune couche source sélectionnée.")
                self._clear_history()
                return
            if layer.type() != 0 or layer.dataProvider().name().lower() != "postgres":
                self.context_label.setText("Choisissez une couche PostgreSQL.")
                self._clear_history()
                return
            selected = layer.selectedFeatureIds()
            mode = self.history_scope.currentData()
            if mode == "object" and len(selected) != 1:
                self._clear_history()
                self.connection_label.setText(
                    "Mode objet : sélectionnez exactement un objet, ou choisissez un historique de couche."
                )
            provider = layer.dataProvider().name()
            self.context_label.setText(
                f"Couche : {layer.name()} — fournisseur : {provider} — "
                f"sélection : {len(selected)} objet(s)"
            )
            if auto and (mode != "object" or len(selected) == 1):
                try:
                    signature = self._prepare_history_page()[-1]
                    same = signature == self._history_query
                except Exception:
                    same = False
                if force_reload or not same:
                    self.load_history(silent=True)
            self._update_actions()

        def _selected_context(self):
            return selected_context(self._resolve_source_layer())

        def _history_context(self):
            layer = self._resolve_source_layer()
            mode = self.history_scope.currentData()
            if mode == "object":
                return selected_context(layer)
            if mode == "layer":
                return layer_context(layer)
            if layer is None or layer.type() != 0 or layer.providerType() != "postgres":
                raise ValueError("Choisissez une couche PostgreSQL pour sa connexion.")
            return layer, None, None, None

        @live_ui
        def _history_scope_changed(self, *args):
            self._clear_history()
            self.refresh_context(auto=True)

        @live_ui
        def _reset_filters(self, *args):
            for edit in (self.user, self.provenance, self.column):
                edit.clear()
            self.cancelable.blockSignals(True)
            self.cancelable.setChecked(False)
            self.cancelable.blockSignals(False)
            self._clear_history()
            self.load_history()

        def _history_mode(self):
            scope = getattr(self, "history_scope", None)
            return scope.currentData() if scope is not None else "object"

        @staticmethod
        def _source_key(layer):
            if layer is None or sip.isdeleted(layer):
                raise ValueError("La couche source n'est plus disponible. Actualisez l'historique.")
            if layer.type() != 0 or layer.providerType() != "postgres":
                raise ValueError("Choisissez une couche source PostgreSQL.")
            # Keep only an in-memory fingerprint, never expose authentication data.
            return layer.id(), hash(layer.source())

        @staticmethod
        def _connection_context_key(spec):
            if spec is None:
                return None
            parameters = getattr(spec, "bridge_parameters", None) or {}
            return hash((
                spec.connection_info, tuple(sorted(spec.tls.items())),
                tuple(sorted(parameters.items())), getattr(spec, "bridge_token", None),
            ))

        def _loaded_history_source(self, check_auth=False):
            layer = self._resolve_source_layer()
            key = self._source_key(layer)
            if (
                self._last_context is None
                or key != self._loaded_source_key
                or self._history_mode() != self._loaded_history_scope
                or self.repository is None
                or self.repository is not self._loaded_repository
            ):
                raise ValueError(
                    "La couche source, sa connexion ou l'historique a changé. Actualisez l'historique."
                )
            if getattr(self, "_history_query", None) is not None and self._query_api_context(
                self._history_query
            ) != self._api_history_context():
                raise ValueError("La session Farois a changé. Actualisez l'historique.")
            if check_auth and self._connection_context_key(
                self._capture_history_source(layer)
            ) != self._loaded_auth_key:
                raise ValueError("L'identité ou la connexion QGIS a changé. Actualisez l'historique.")
            return layer

        def _ensure_repository(self, layer):
            key = self._source_key(layer)
            if self.repository is not None and self._repository_key == key:
                return
            if self.repository is not None:
                self._signals.replace_database(None)
            self.repository = None
            self._repository_key = None
            self.repository = repository_for_layer(layer)
            self._signals.replace_database(self.repository)
            self._repository_key = key

        @live_ui
        def _periodic_refresh_changed(self, enabled):
            if enabled:
                self.refresh_timer.start()
            else:
                self.refresh_timer.stop()

        @live_ui
        def _auto_refresh(self):
            if (
                self.isVisible()
                and self.auto_refresh.isChecked()
                and not self._undo_in_progress
                and not self._navigation_in_progress
                and not self._loading
                and self._pages_loaded <= 1
                and not self.search_timer.isActive()
            ):
                self.refresh_context(auto=True, force_reload=True)

        @live_ui
        def _schedule_filters_changed(self, *args):
            self._clear_history()
            self.connection_label.setText("Recherche dans tout l’historique autorisé…")
            self._update_paging_button()
            self._update_actions()
            self.search_timer.start()

        @live_ui
        def _filters_changed(self, *args):
            self.search_timer.stop()
            self.load_history(silent=True)

        @staticmethod
        def _history_cache_rows():
            try:
                from qgis.core import QgsSettings
                value = int(QgsSettings().value("farois_audit_rollback/history_cache_rows", 2000))
            except (ImportError, ValueError, TypeError):
                value = 2000
            return max(200, min(value, 10000))

        def _capture_history_source(self, layer):
            return capture_connection_context(layer)

        def _submit_history_page(self, spec, parameters, finished):
            return submit_history_page(spec, parameters, finished)

        def _invalidate_history_request(self):
            self._history_generation += 1
            self._active_history_request = None
            task, self._history_task = self._history_task, None
            if task is not None:
                task.cancel()
            self._loading = False

        def _api_history_context(self):
            api = getattr(self, "api", None)
            admin = self._admin_api()
            return (
                admin, getattr(api, "user_id", None) if admin else None,
                getattr(api, "permissions", {}).get("rollback_own", True) if admin else True,
            )

        @staticmethod
        def _query_api_context(signature):
            parameters = dict(signature[2])
            return parameters["admin_view"], parameters["admin_user_id"], parameters["admin_rollback_own"]

        def _history_parameters(self, schema, table, record_id):
            api = getattr(self, "api", None)
            admin = self._admin_api()
            return dict(
                schema_name=schema, table_name=table, record_id=record_id,
                user=self.user.text().strip(), provenance=self.provenance.text().strip(),
                column=self.column.text().strip(), cancelable_only=self.cancelable.isChecked(),
                limit=200, admin_view=admin,
                admin_user_id=getattr(api, "user_id", None) if admin else None,
                admin_rollback_own=getattr(api, "permissions", {}).get("rollback_own", True) if admin else True,
            )

        @live_ui
        def load_history(self, *args, silent=False):
            if self._undo_in_progress or self._navigation_in_progress or self._context_menu_open:
                return
            self.search_timer.stop()
            selected_ids = [entry.change_id for entry in self._selected_history_entries()]
            try:
                prepared = self._prepare_history_page()
            except Exception:
                self._clear_history()
                self._start_history_page(False, silent, selected_ids)
                return
            same = prepared[-1] == self._history_query
            if same and self._loading:
                return  # same query already in flight; keep its task and callback
            if same and self._loaded_source_key is not None:
                self._invalidate_history_request()
                self._history_read_error = None
                self._next_cursor = None
                self._pages_loaded = 0
                self._history_rows_seen = 0
            else:
                self._clear_history()
            self._start_history_page(False, silent, selected_ids, prepared=prepared)

        @live_ui
        def load_more_history(self, *args):
            if self._loading or self._next_cursor is None or self._undo_in_progress:
                return
            self._start_history_page(True, True)

        @live_ui
        def _history_scroll_changed(self, value):
            scroll = self.table.verticalScrollBar()
            if value > 0 and value >= scroll.maximum() - 2:
                self.load_more_history()

        def _prepare_history_page(self):
            layer, schema, table, record_id = self._history_context()
            source_key = self._source_key(layer)
            mode = self._history_mode()
            parameters = self._history_parameters(schema, table, record_id)
            spec = self._capture_history_source(layer)
            auth_key = self._connection_context_key(spec)
            signature = (source_key, mode, tuple(parameters.items()), auth_key)
            return record_id, source_key, mode, parameters, spec, signature

        def _start_history_page(self, append, silent, selected_ids=None, prepared=None):
            try:
                record_id, source_key, mode, parameters, spec, signature = (
                    prepared if prepared is not None else self._prepare_history_page()
                )
                # Auth expansion is only inspected here on GUI, never in the worker.
                if append and signature != self._history_query:
                    raise ValueError("La source ou les filtres ont changé. Actualisez l'historique.")
                if not append:
                    self._history_query = signature
                parameters["before"] = self._next_cursor if append else None
                self._page_request_serial += 1
                token = self._history_generation, self._page_request_serial, signature
                self._active_history_request = token
                self._loading = True
                self.connection_label.setText(
                    "Chargement de l’historique… La recherche porte sur tout le périmètre autorisé."
                )
                self._update_paging_button()
                self._update_actions()
                owner = ref(self)

                def finished(exception, page, repository):
                    panel = owner()
                    if panel is None or not panel.is_usable():
                        if repository is not None:
                            repository.close()
                        return
                    panel._finish_history_page(
                        token, source_key, mode, record_id, append, silent,
                        selected_ids, exception, page, repository,
                    )

                task = self._submit_history_page(spec, parameters, finished)
                if self._active_history_request == token:
                    self._history_task = task
            except Exception as exc:
                self._loading = False
                if not append:
                    self._clear_history()
                    self._history_read_error = str(exc)
                self.connection_label.setText(f"Lecture impossible : {exc}")
                self._update_paging_button()
                self._update_actions()
                if not silent:
                    QMessageBox.critical(self, "Farois", str(exc))

        def _finish_history_page(
            self, token, source_key, mode, record_id, append, silent,
            selected_ids, exception, page, repository,
        ):
            if token != self._active_history_request:
                if repository is not None and repository is not self.repository:
                    repository.close()
                return
            self._history_task = None
            try:
                if (
                    self._source_key(self._resolve_source_layer()) != source_key
                    or self._history_mode() != mode
                    or self._connection_context_key(
                        self._capture_history_source(self._resolve_source_layer())
                    ) != token[2][3]
                    or self._query_api_context(token[2]) != self._api_history_context()
                ):
                    raise ValueError(
                        "La couche source ou sa connexion a changé pendant la lecture. Actualisez l'historique."
                    )
                if exception is not None:
                    raise exception
                if page is None:
                    self.connection_label.setText("Chargement de l’historique annulé.")
                    return
                if repository is None:
                    raise ValueError("La connexion de lecture n'est plus disponible.")
                if not append:
                    spec = self._capture_history_source(self._resolve_source_layer())
                    if spec is not None:
                        bind_repository_session(
                            repository, self._resolve_source_layer(), getattr(spec, "bridge_token", None)
                        )
                    self._signals.replace_database(repository)
                    self.repository = repository
                    self._repository_key = source_key
                elif self.repository is not self._loaded_repository:
                    raise ValueError("La connexion du panneau a changé. Actualisez l'historique.")
                self._server_filtered = True
                rows = page["items"]
                entries = [self._entry_view(HistoryEntry.from_row(row)) for row in rows]
                self._next_cursor = page["next_cursor"]
                self._history_rows_seen += len(rows)
                self._pages_loaded += 1
                self._last_context = source_key[0], record_id
                self._loaded_source_key = source_key
                self._loaded_history_scope = mode
                self._loaded_repository = self.repository
                self._loaded_auth_key = token[2][3]
                if not self.repository.engine_available:
                    self.cancelable.blockSignals(True)
                    self.cancelable.setChecked(False)
                    self.cancelable.blockSignals(False)
                    key, loaded_mode, filters, auth = self._history_query
                    filters = dict(filters)
                    filters["cancelable_only"] = False
                    self._history_query = key, loaded_mode, tuple(filters.items()), auth
                if append:
                    selected = [entry.change_id for entry in self._selected_history_entries()]
                    added, evicted = self.model.append_entries(entries, self._cache_rows)
                    self._append_history_rows(added, evicted, selected)
                else:
                    self.model.set_entries(entries)
                    self._render(selected_ids)
                self.cancelable.setEnabled(bool(self.repository.engine_available))
                self.cancelable.setToolTip("Filtrer les résultats sur tout l’historique autorisé.")
                scope_label = {
                    "object": f"Objet : {record_id}", "layer": "Changements récents de la couche source",
                    "visible": "Tous les changements visibles par cette connexion",
                }[mode]
                self.context_label.setText(scope_label)
                cached = len(self.model.entries)
                summary = f"{cached} entrée(s) chargée(s), {cached} affichée(s). "
                if not cached:
                    summary += "Aucun changement visible ne correspond à la recherche. "
                elif self._history_rows_seen > cached:
                    summary += (
                        f"{self._history_rows_seen} parcourues ; seules les {self._cache_rows} "
                        "dernières chargées restent en mémoire. "
                    )
                if self._next_cursor is None:
                    summary += "Fin des résultats. "
                summary += "La recherche couvre tout l’historique autorisé."
                self.connection_label.setText(summary)
            except Exception as exc:
                if not append:
                    self._clear_history()
                    self._history_read_error = str(exc)
                self.connection_label.setText(f"Lecture impossible : {exc}")
                if not silent:
                    QMessageBox.critical(self, "Farois", str(exc))
            finally:
                if repository is not None and repository is not self.repository:
                    repository.close()
                if self._active_history_request == token:
                    self._active_history_request = None
                self._loading = False
                self._update_paging_button()
                self._update_actions()

        def _update_paging_button(self):
            button = getattr(self, "more_history", None)
            if button is None:
                return
            button.setEnabled(not self._loading and self._next_cursor is not None)
            button.setText(
                "Chargement…" if self._loading
                else "Charger davantage" if self._next_cursor is not None
                else "Fin des résultats"
            )

        def _append_history_rows(self, added, evicted, selected_ids):
            self.table.blockSignals(True)
            self.table.setUpdatesEnabled(False)
            try:
                for _ in range(evicted):
                    self.table.removeRow(0)
                start = self.table.rowCount()
                self.table.setRowCount(start + len(added))
                for index, entry in enumerate(added, start):
                    self._set_history_row(index, entry)
                self.table.clearSelection()
                self.table.setCurrentCell(-1, -1)
                wanted = {str(value) for value in selected_ids}
                for index, entry in enumerate(self.model.entries):
                    if str(entry.change_id) in wanted:
                        model_index = self.table.model().index(index, 0)
                        self.table.selectionModel().select(
                            model_index,
                            QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows,
                        )
                        self.table.selectionModel().setCurrentIndex(
                            model_index, QItemSelectionModel.SelectionFlag.NoUpdate
                        )
            finally:
                self.table.setUpdatesEnabled(True)
                self.table.blockSignals(False)

        def _set_history_row(self, r, e):
            values = [
                e.changed_at,
                e.username,
                e.table_name,
                e.record_id,
                e.label,
                e.operation,
                columns_label(e),
                summary_text(e),
                e.provenance,
                e.status_message,
                e.transaction_id,
            ]
            tooltip = json.dumps(
                {"Utilisateur": e.username, "Libellé": e.label, "Provenance": e.provenance,
                 "Colonnes": e.changed_columns, "Annulation": e.status_message},
                ensure_ascii=False, default=str,
            )
            for c, value in enumerate(values):
                item = QTableWidgetItem(str(value or ""))
                if not e.can_undo:
                    item.setForeground(Qt.GlobalColor.gray)
                item.setToolTip(tooltip)
                if c == self.HEADERS.index("Avant → après"):
                    full = summary_text(e, full=True)
                    if full:
                        item.setToolTip(full if len(full) <= 5000 else full[:5000] + "… (Voir les valeurs avant/après)")
                self.table.setItem(r, c, item)

        @live_ui
        def _render(self, selected_id=None):
            entries = self._filtered_entries()
            selected_ids = (
                {str(value) for value in selected_id}
                if isinstance(selected_id, (list, tuple, set))
                else {str(selected_id)}
                if selected_id is not None
                else set()
            )
            self.table.blockSignals(True)
            self.table.clearSelection()
            self.table.setCurrentCell(-1, -1)
            self.table.setRowCount(len(entries))
            for r, e in enumerate(entries):
                self._set_history_row(r, e)
                if str(e.change_id) in selected_ids:
                    index = self.table.model().index(r, 0)
                    self.table.selectionModel().select(
                        index, QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows
                    )
                    self.table.selectionModel().setCurrentIndex(
                        index, QItemSelectionModel.SelectionFlag.NoUpdate
                    )
            self.table.blockSignals(False)
            self.table.resizeColumnsToContents()
            self._update_actions()

        @live_ui
        def _clear_history(self):
            self._invalidate_history_request()
            self._history_query = None
            self._history_read_error = None
            self._next_cursor = None
            self._pages_loaded = 0
            self._history_rows_seen = 0
            self._last_context = None
            self._loaded_source_key = None
            self._loaded_history_scope = None
            self._loaded_repository = None
            self._loaded_auth_key = None
            self.model.set_entries([])
            self.table.setRowCount(0)
            self._update_paging_button()
            self._update_actions()

        def _pending_edit_reason(self, entry):
            """Raison de blocage si une couche de la table de l'entrée a des
            modifications non enregistrées (sinon None). Même règle pour
            l'état des actions et la revérification avant l'appel."""
            project = QgsProject.instance() if hasattr(QgsProject, "instance") else None
            if project is None or entry is None:
                return None
            layer = pending_edit_layer(
                entry,
                self._resolve_source_layer(),
                list(project.mapLayers().values()),
                sip.isdeleted,
            )
            if layer is None:
                return None
            return (
                "Enregistrez ou annulez d'abord les modifications de la couche "
                f"« {layer.name()} »."
            )

        def action_states(self):
            if not self.is_usable():
                return (False, "Panneau fermé."), (False, "Panneau fermé.")
            if getattr(self, "_loading", False):
                reason = "Chargement de l'historique en cours."
                return (False, reason), (False, reason)
            if getattr(self, "_history_read_error", None) and self._last_context is None:
                reason = self._history_read_error
                return (False, reason), (False, reason)
            if len(self._selected_history_entries()) > 1:
                reason = "Sélectionnez une seule modification pour une annulation."
                return (False, reason), (False, reason)
            entry = self._entry_for_current_row()
            try:
                self._loaded_history_source()
                if self._history_mode() == "object" and not self._admin_api():
                    layer, _, _, record_id = self._selected_context()
                    current = self._last_context == (layer.id(), record_id)
                else:
                    # Layer/visible history targets the chosen audit row. No map
                    # selection is needed, and SQL still checks its author/scope.
                    current = True
                    if entry is not None:
                        if entry.already_undone:
                            raise ValueError("Modification déjà annulée")
                        if not entry.can_undo:
                            raise ValueError(entry.status_message)
                        if not entry.in_engine and getattr(
                            self.repository, "engine_contract", None
                        ) != "reason":
                            raise ValueError("Changement hors périmètre du moteur d'annulation.")
                        if self._history_mode() != "object":
                            navigation_target(entry)
            except (ValueError, RuntimeError, AttributeError) as exc:
                reason = str(exc) or "La source n'est plus disponible. Actualisez l'historique."
                return (False, reason), (False, reason)
            if self.repository is not None and not self.repository.engine_available:
                reason = (
                    "Le moteur d’annulation Farois est indisponible pour cette connexion "
                    "(installation, contrat ou droits PostgreSQL)."
                )
                return (False, reason), (False, reason)
            blocked = self._pending_edit_reason(self._entry_for_current_row())
            if blocked:
                return (False, blocked), (False, blocked)
            return action_states(
                self._entry_for_current_row(),
                connected=self.repository is not None,
                current=current and not self._undo_in_progress,
            )

        @live_ui
        def _update_actions(self):
            self.actionsChanged.emit()

        def _navigation_state(self):
            try:
                entries = self._selected_history_entries()
                if not entries:
                    raise ValueError(
                        "Sélectionnez une ou plusieurs lignes de l’historique."
                    )
                for entry in entries:
                    navigation_target(entry)
                return (
                    not self._navigation_in_progress and not self._undo_in_progress,
                    "Retrouver les objets dans les couches PostgreSQL chargées de la même connexion.",
                )
            except ValueError as exc:
                return False, str(exc)

        @live_ui
        def _history_context_menu(self, position):
            item = self.table.itemAt(position)
            selected_rows = {
                i.row() for i in self.table.selectionModel().selectedRows()
            }
            if item is not None and item.row() not in selected_rows:
                self.table.clearSelection()
                self.table.setCurrentCell(item.row(), item.column())
                self.table.selectRow(item.row())
            menu = QMenu(self)
            menu.setToolTipsVisible(True)
            identify = zoom = select = edit = details = undo = transaction = None
            if item is not None:
                identify = menu.addAction("Identifier les objets")
                zoom = menu.addAction("Zoomer sur les objets")
                select = menu.addAction("Sélectionner les objets")
                edit = menu.addAction("Modifier l'objet")
                edit.setEnabled(
                    len(self._selected_history_entries()) == 1
                    and self._navigation_state()[0]
                )
                edit.setToolTip(
                    "Ouvrir les attributs actuels en édition QGIS ; enregistrer ensuite les modifications dans QGIS."
                )
                details = menu.addAction("Voir les valeurs avant/après")
                details.setEnabled(len(self._selected_history_entries()) == 1)
                enabled, reason = self._navigation_state()
                for action in (identify, zoom, select):
                    action.setEnabled(enabled)
                    action.setToolTip(reason)
                menu.addSeparator()
                undo = menu.addAction("Annuler la modification")
                transaction = menu.addAction("Annuler la transaction")
                for action, (enabled, reason) in zip(
                    (undo, transaction), self.action_states()
                ):
                    action.setEnabled(enabled)
                    action.setToolTip(reason)
                    if not enabled:
                        action.setText(disabled_action_text(action.text(), reason))
                menu.addSeparator()
            refresh = menu.addAction("Actualiser l’historique")
            reset = menu.addAction("Réinitialiser les filtres")
            api = getattr(self, "api", None)
            sync = getattr(self, "_bridge_sync", None)
            bridge_managed = sync is not None and sync.managed
            farois = menu.addAction(
                "Synchroniser avec Bridge" if bridge_managed else "Se déconnecter de Farois"
                if api is not None and api.connected
                else "Se connecter à Farois…"
            )
            idle = not self._navigation_in_progress and not self._undo_in_progress
            refresh.setEnabled(idle)
            reset.setEnabled(idle)
            farois.setEnabled(idle and api is not None)
            self._context_menu_open = True
            try:
                chosen = menu.exec(self.table.viewport().mapToGlobal(position))
            finally:
                self._context_menu_open = False
                if not sip.isdeleted(menu):
                    menu.deleteLater()
            if self.is_usable() and chosen is not None and chosen.isEnabled():
                if chosen is identify:
                    self.identify_history_object()
                elif chosen is edit:
                    self.edit_history_object()
                elif chosen is details:
                    entry = self._entry_for_current_row()
                    if entry is not None:
                        show_change_details(entry, self)
                elif chosen is zoom:
                    self.zoom_history_objects()
                elif chosen is select:
                    self.select_history_object()
                elif chosen is undo:
                    self.undo_selected()
                elif chosen is transaction:
                    self.undo_transaction_selected()
                elif chosen is refresh:
                    self.load_history()
                elif chosen is reset:
                    self._reset_filters()
                elif chosen is farois:
                    if bridge_managed:
                        self.connect_farois()
                    elif api.connected:
                        self.disconnect_farois()
                    else:
                        self.connect_farois()

        @live_ui
        def select_history_object(self, *args):
            self._navigate_history_object(identify=False)

        @live_ui
        def identify_history_object(self, *args):
            self._navigate_history_object(identify=True)

        @live_ui
        def edit_history_object(self, *args):
            if len(self._selected_history_entries()) != 1:
                QMessageBox.warning(
                    self, "Farois", "Sélectionnez un seul objet à modifier."
                )
                return
            self._navigate_history_object(identify=True, edit=True)

        @live_ui
        def zoom_history_objects(self, *args):
            self._navigate_history_object(identify=False, zoom=True)

        @live_ui
        def _navigate_history_object(self, identify, zoom=False, edit=False):
            if self._navigation_in_progress or self._undo_in_progress:
                return
            entries = self._selected_history_entries()
            self._navigation_in_progress = True
            navigated = False
            try:
                targets = resolve_history_features(
                    entries,
                    self._resolve_source_layer(),
                    QgsProject.instance().mapLayers().values(),
                    sip.isdeleted,
                    resolver=find_history_feature,
                )
                if zoom and any(
                    not layer.isSpatial()
                    or not feature.hasGeometry()
                    or feature.geometry().isEmpty()
                    for layer, feature in targets
                ):
                    raise ValueError(
                        "Zoom impossible : un objet n'a pas de géométrie utilisable."
                    )
                self._update_actions()
                groups = {}
                for layer, feature in targets:
                    groups.setdefault(layer.id(), (layer, []))[1].append(feature.id())
                for layer, ids in groups.values():
                    layer.selectByIds(ids)
                    layer.triggerRepaint()
                layer = targets[0][0]
                index = self.layer_combo.findData(layer.id())
                if index >= 0:
                    self.layer_combo.blockSignals(True)
                    self.layer_combo.setCurrentIndex(index)
                    self.layer_combo.blockSignals(False)
                self.iface.setActiveLayer(layer)
                navigated = True
                self.navigation_label.setText(
                    f"Objet sélectionné : {len(targets)} objet(s) dans {len(groups)} couche(s)."
                )
                if zoom:
                    canvas = self.iface.mapCanvas()
                    canvas.zoomToSelected([group[0] for group in groups.values()])
                    canvas.refresh()
                if identify:
                    from qgis.gui import QgsAttributeDialog, QgsAttributeEditorContext

                    for number, (layer, feature) in enumerate(targets, 1):
                        if not self.is_usable() or sip.isdeleted(layer):
                            break
                        if edit and not layer.isEditable() and not layer.startEditing():
                            raise ValueError(
                                "Cette couche ne permet pas l'édition avec la connexion actuelle."
                            )
                        context = QgsAttributeEditorContext()
                        form_mode = (
                            QgsAttributeEditorContext.Mode.SingleEditMode
                            if edit
                            else QgsAttributeEditorContext.Mode.IdentifyMode
                        )
                        context.setAttributeFormMode(form_mode)
                        context.setAllowCustomUi(False)
                        dialog = QgsAttributeDialog(
                            layer, feature, False, self, True, context
                        )
                        try:
                            dialog.setMode(form_mode)
                            dialog.setWindowTitle(
                                "Farois — Modifier l'objet (enregistrer ensuite dans QGIS)"
                                if edit
                                else f"Farois — Identifier {number}/{len(targets)} (lecture seule)"
                            )
                            dialog.exec()
                        finally:
                            if not sip.isdeleted(dialog):
                                dialog.deleteLater()
            except Exception as exc:
                if self.is_usable():
                    self.navigation_label.setText(str(exc))
                    QMessageBox.warning(
                        self, "Farois — Objet de l’historique", str(exc)
                    )
            finally:
                self._navigation_in_progress = False
                if self.is_usable():
                    if navigated:
                        self.refresh_context(auto=True)
                        self._render([entry.change_id for entry in entries])
                    self._update_actions()

        def _entry_for_current_row(self):
            row = self.table.currentRow()
            entries = self._filtered_entries()
            if hasattr(self.table, "selectionModel") and row not in {
                i.row() for i in self.table.selectionModel().selectedRows()
            }:
                return None
            return entries[row] if 0 <= row < len(entries) else None

        def _selected_history_entries(self):
            if not hasattr(self.table, "selectionModel"):
                entry = self._entry_for_current_row()
                return [entry] if entry is not None else []
            entries = self._filtered_entries()
            rows = sorted(i.row() for i in self.table.selectionModel().selectedRows())
            return [entries[row] for row in rows if 0 <= row < len(entries)]

        def _filtered_entries(self):
            if getattr(self, "_server_filtered", False):
                return self.model.entries
            return self.model.filtered(
                user=self.user.text(),
                provenance=self.provenance.text(),
                column=self.column.text(),
                cancelable_only=self.cancelable.isChecked(),
            )

        def undo_selected(self):
            self._request_undo(transaction=False)

        def undo_transaction_selected(self):
            self._request_undo(transaction=True)

        @live_ui
        def _request_undo(self, transaction):
            entry = self._entry_for_current_row()
            enabled, refusal = self.action_states()[int(transaction)]
            if not enabled:
                QMessageBox.warning(self, "Farois", refusal)
                return
            admin = self._admin_api()
            object_selection = self._history_mode() == "object" and not admin
            try:
                layer = self._loaded_history_source(check_auth=True)
                source_key = self._loaded_source_key
                history_scope = self._loaded_history_scope
                if object_selection:
                    layer, _, _, record_id = self._selected_context()
                    context = (layer.id(), record_id)
                    selected_ids = layer.selectedFeatureIds()
            except (ValueError, RuntimeError, AttributeError) as exc:
                QMessageBox.warning(self, "Farois", str(exc))
                self._update_actions()
                return
            repository = self.repository
            target_id = transaction_uuid(entry) if transaction else entry.change_id
            self._undo_in_progress = True
            self._update_actions()
            try:
                label = entry.label or entry.record_id
                table = f"{entry.schema_name}.{entry.table_name}" if entry.schema_name else entry.table_name
                if transaction:
                    title = "Confirmer l'annulation de la transaction"
                    message = (
                        f"Annuler toute la transaction {str(target_id)[:8]} "
                        f"à partir de « {label} » ({table}) "
                        "(y compris les autres objets et cascades) ?"
                    )
                else:
                    title = "Confirmer l'annulation de la modification"
                    message = (
                        f"Annuler la modification de « {label} » "
                        f"({table}) ?"
                    )
                if (
                    QMessageBox.question(
                        self,
                        title,
                        message,
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No,
                    )
                    != QMessageBox.StandardButton.Yes
                ):
                    return
                reason = AUTO_REASON
                if not self.is_usable():
                    return
                self._loaded_history_source(check_auth=True)
                if (
                    self.repository is not repository
                    or self._loaded_source_key != source_key
                    or self._loaded_history_scope != history_scope
                    or self._admin_api() != admin
                    or self._entry_for_current_row() is not entry
                    or not any(item is entry for item in self.model.entries)
                ):
                    raise ValueError(
                        "La source ou la ligne d'historique a changé pendant la confirmation. Actualisez l'historique."
                    )
                if object_selection:
                    current_layer, _, _, current_id = self._selected_context()
                    if (current_layer.id(), current_id) != context:
                        raise ValueError(
                            "La couche source ou la sélection a changé. Actualisez l'historique."
                        )
                blocked = self._pending_edit_reason(entry)
                if blocked:
                    raise ValueError(blocked)
                if admin:
                    undo_id = self._undo_via_api(entry, transaction, target_id, reason)
                    if undo_id is None:
                        return
                elif transaction:
                    undo_id = repository.revert_transaction(target_id, reason)
                else:
                    undo_id = repository.revert_change(target_id, reason)
                if isinstance(undo_id, dict) and (
                    undo_id.get("success") is False or undo_id.get("conflicts")
                ):
                    QMessageBox.warning(
                        self,
                        "Farois — Refus / conflits",
                        json.dumps(undo_id, ensure_ascii=False, default=str),
                    )
                    return
                if admin or not object_selection:
                    self._reload_entry_layers(entry)
                else:
                    layer.reload()
                    layer.selectByIds(selected_ids)
                    layer.triggerRepaint()
                self._notify("Annulation enregistrée.")
            except Exception as exc:
                if self.is_usable():
                    QMessageBox.critical(self, "Farois", str(exc))
            finally:
                self._undo_in_progress = False
                self._render_api_status()
                self.load_history(silent=True)
                self._update_actions()

        def _wire_selection_signal(self, layer):
            # Raster layers do not expose selectionChanged; never retain them here.
            if layer is not None and (sip.isdeleted(layer) or layer.type() != 0):
                layer = None
            previous = getattr(self, "_connected_selection_layer", None)
            if previous is layer:
                return
            if previous is not None and not sip.isdeleted(previous):
                try:
                    self._signals.disconnect(
                        previous.selectionChanged, self._on_selection_changed
                    )
                except (TypeError, RuntimeError, AttributeError):
                    pass
            self._connected_selection_layer = layer
            if layer is not None:
                self._signals.connect(
                    layer.selectionChanged, self._on_selection_changed, layer
                )

        def _admin_api(self):
            api = getattr(self, "api", None)
            sync = getattr(self, "_bridge_sync", None)
            if sync is not None and sync.managed and not sync.current():
                return False
            return api is not None and api.is_admin

        def _admin_access_notice(self):
            api = getattr(self, "api", None)
            if api is None or not api.connected:
                sync = getattr(self, "_bridge_sync", None)
                if sync is not None and sync.managed:
                    return "Synchronisez la connexion Bridge pour vérifier vos droits d’annulation des autres."
                return (
                    "Connectez-vous à Farois avec un compte autorisé pour annuler "
                    "les changements des autres utilisateurs."
                )
            profile = getattr(api, "profile", None)
            if getattr(profile, "role", None) in {"SYSTEM", "TEAM_LEADER"}:
                return f"Le rôle {profile.role} n’est pas éligible à l’annulation des autres."
            permissions = getattr(api, "permissions", {})
            if permissions.get("history_access") is False:
                return "Accès à l’Historique désactivé dans Administration > Plugins QGIS."
            if permissions.get("rollback_others") is False:
                return "Annulation des changements des autres non accordée dans Administration > Plugins QGIS."
            return "Reconnectez-vous à Farois pour vérifier vos permissions d’annulation."

        @live_ui
        def _api_connection_clicked(self, *args):
            sync = getattr(self, "_bridge_sync", None)
            if sync is not None:
                sync.poll(force=True)
                if sync.managed:
                    return
            api = getattr(self, "api", None)
            if api is not None and api.connected:
                self.disconnect_farois()
            else:
                self.connect_farois()

        def _entry_view(self, entry):
            if self._admin_api():
                api = self.api
                author = (entry.raw or {}).get("undo_author_id") if isinstance(entry.raw, dict) else None
                if author and str(author) == getattr(api, "user_id", None):
                    if getattr(api, "permissions", {}).get("rollback_own") is not True:
                        return replace(
                            entry, can_undo=False,
                            refusal_reason="Annulation de vos changements désactivée par l’administrateur.",
                        )
                return entry.as_admin()
            # Only enrich this known identity refusal. Preserve every other SQL
            # refusal (window, engine, conflict...), and never enable the action.
            if (
                not entry.can_undo and entry.in_engine
                and entry.refusal_reason == "Modification effectuée par un autre utilisateur"
            ):
                return replace(
                    entry, refusal_reason=f"{entry.refusal_reason}. {self._admin_access_notice()}"
                )
            return entry

        def _render_api_status(self):
            label = getattr(self, "api_label", None)
            if label is None or sip.isdeleted(label):
                return
            api = getattr(self, "api", None)
            notice = getattr(self, "_api_notice", None)
            button = getattr(self, "api_connect", None)
            if button is not None and not sip.isdeleted(button):
                button.setEnabled(api is not None)
                sync = getattr(self, "_bridge_sync", None)
                button.setText("Synchroniser avec Bridge" if sync is not None and sync.managed else (
                    "Se déconnecter de Farois" if api is not None and api.connected else "Se connecter à Farois…"
                ))
                if sync is not None and sync.managed:
                    button.setToolTip(
                        "Utilise la connexion nominative Bridge sans nouvelle saisie. "
                        "Les permissions sont vérifiées par Farois ; changer de compte ou "
                        "fermer Bridge invalide cet accès."
                    )
            if api is not None and api.connected:
                text = f"Farois : {api.profile.email} ({api.profile.role})"
                sync = getattr(self, "_bridge_sync", None)
                if sync is not None and sync.managed:
                    text += " — synchronisé avec Bridge"
                if not self._admin_api():
                    text += f" — {self._admin_access_notice()}"
                label.setText(text)
            elif notice:
                label.setText(notice)
            else:
                label.setText(
                    "Farois : non connecté — " + self._admin_access_notice()
                )

        def _prefill_email(self, api):
            """Dernière adresse saisie, sinon celle du profil, sinon celle de Bridge."""
            return (
                getattr(api, "last_email", "")
                or (api.profile.email if api.profile else "")
                or bridge_email()
            )

        def auto_connect_farois(self):
            """Reprend la session mémorisée, sans aucun dialogue (bandeau seulement).

            401 : jeton oublié. API injoignable ou autre erreur : jeton gardé pour
            un nouvel essai. Compte non admin : session fermée. Renvoie l'issue
            (AUTO_*), ou None s'il n'y avait rien à reprendre.
            """
            sync = getattr(self, "_bridge_sync", None)
            if sync is not None:
                sync.poll()
                if sync.managed:
                    return None
            api, store = getattr(self, "api", None), getattr(self, "store", None)
            if api is None or store is None or api.connected:
                return None
            saved = store.load()
            if not saved:
                return None
            email, refresh_token = saved
            if email and not getattr(api, "last_email", ""):
                api.last_email = email
            try:
                profile = api.resume(refresh_token)
            except FaroisNotAuthenticated:
                store.clear()
                self._api_notice, outcome = SESSION_EXPIRED, AUTO_EXPIRED
            except FaroisApiUnavailable:
                self._api_notice, outcome = API_UNREACHABLE, AUTO_UNREACHABLE
            except Exception as exc:
                self._api_notice = f"Farois : connexion automatique impossible — {exc}"
                outcome = AUTO_FAILED
            else:
                if profile.role not in {"SYSTEM", "TEAM_LEADER"}:
                    self._api_notice = None
                    self.api_session_changed()
                    return AUTO_CONNECTED
                refusal = self._admin_access_notice()
                store.clear()
                api.logout()
                self._api_notice = (
                    f"Farois : le compte {profile.email} a le rôle {profile.role} — "
                    f"connexion automatique annulée. {refusal}"
                )
                outcome = AUTO_NOT_ADMIN
            self._render_api_status()
            return outcome

        def connect_farois(self, credentials=None):
            sync = getattr(self, "_bridge_sync", None)
            if sync is not None:
                sync.poll(force=True)
                if sync.managed:
                    return
            api = getattr(self, "api", None)
            if api is None:
                return
            if credentials is None:
                # Session mémorisée gardée (API injoignable plus tôt…) : la reprendre
                # sans mot de passe ; le dialogue seulement si elle échoue.
                if not api.connected and self.auto_connect_farois() == AUTO_CONNECTED:
                    return
                credentials = ask_credentials(self, self._prefill_email(api))
            if not credentials:
                return
            self._api_notice = None  # choix explicite : l'échec automatique est périmé
            was_connected = api.connected
            try:
                api.login(*credentials)
            except Exception as exc:
                QMessageBox.critical(self, "Farois", str(exc))
                if was_connected:
                    self.api_session_changed()
                else:
                    self._render_api_status()
                return
            if api.profile.role in {"SYSTEM", "TEAM_LEADER"}:
                refusal = self._admin_access_notice()
                store = getattr(self, "store", None)
                if store is not None:
                    store.clear()
                api.logout()
                self._api_notice = f"Farois : {refusal}"
                QMessageBox.warning(
                    self,
                    "Farois",
                    refusal,
                )
            self.api_session_changed()

        def disconnect_farois(self):
            sync = getattr(self, "_bridge_sync", None)
            if sync is not None and sync.managed:
                self._api_notice = "La connexion Farois est synchronisée avec Bridge. Déconnectez-vous dans Bridge."
                self._render_api_status()
                return
            api, store = getattr(self, "api", None), getattr(self, "store", None)
            if api is not None:
                api.logout()
            if store is not None:
                store.clear()
            self._api_notice = None
            self.api_session_changed()

        def api_session_changed(self):
            self._render_api_status()
            self.load_history(silent=True)

        def _undo_via_api(self, entry, transaction, target_id, reason):
            """Envoie l'annulation à l'API ; None si rien n'a été annulé (déjà signalé)."""
            if len(reason.strip()) > REASON_MAX_LENGTH:
                QMessageBox.warning(
                    self,
                    "Farois",
                    f"Motif trop long ({len(reason.strip())} caractères, "
                    f"{REASON_MAX_LENGTH} au maximum) : rien n'a été envoyé.",
                )
                return None
            api = self.api
            send = api.revert_transaction if transaction else api.revert_change
            mode = "RESTORE" if not transaction and entry.operation == "DELETE" else "FIELD"
            try:
                result = send(target_id, mode, reason)
            except FaroisApiUnavailable as exc:
                self._warn_uncertain(exc)
                return None
            except FaroisNotAuthenticated:
                self._render_api_status()
                QMessageBox.warning(
                    self,
                    "Farois",
                    "Session Farois expirée : reconnectez-vous puis relancez l'annulation. "
                    "Rien n'a été annulé.",
                )
                return None
            except FaroisConflict as conflict:
                if mode == "RESTORE" or not conflict.forceable or api.profile.role != "ADMIN":
                    raise
                if not self._confirm_force(conflict, transaction):
                    return None
                try:
                    result = send(target_id, "FORCE", reason)
                except FaroisApiUnavailable as exc:
                    self._warn_uncertain(exc)
                    return None
            if not undo_had_effect(result):
                # 200 sans aucun effet (changes vide, rien de restauré/annulé).
                self._notify(
                    "Rien n'a été annulé : l'API Farois n'a rapporté aucun effet "
                    "(modification déjà annulée ou sans changement).",
                    warning=True,
                )
                return None
            return result

        def _reload_entry_layers(self, entry):
            """Recharge les couches de la table annulée (connexion de la source).

            À défaut, la couche source. La sélection n'est rétablie qu'en mode
            objet ; ailleurs elle n'est pas touchée.
            """
            source = self._resolve_source_layer()
            project = QgsProject.instance() if hasattr(QgsProject, "instance") else None
            layers = []
            if entry.schema_name and entry.table_name and project is not None:
                try:
                    layers = matching_layers(
                        entry.schema_name,
                        entry.table_name,
                        source,
                        list(project.mapLayers().values()),
                        sip.isdeleted,
                    )
                except ValueError:
                    layers = []
            if not layers and source is not None and not sip.isdeleted(source):
                layers = [source]
            scope = getattr(self, "history_scope", None)
            keep_selection = scope is not None and scope.currentData() == "object"
            for layer in layers:
                selected_ids = layer.selectedFeatureIds() if keep_selection else None
                layer.reload()
                if keep_selection:
                    layer.selectByIds(selected_ids)
                layer.triggerRepaint()

        def _notify(self, text, warning=False):
            """Message court dans la barre de messages QGIS (rien si indisponible)."""
            try:
                bar = self.iface.messageBar()
                (bar.pushWarning if warning else bar.pushSuccess)("Farois", text)
            except (AttributeError, RuntimeError):
                pass

        def _warn_uncertain(self, exc):
            QMessageBox.warning(
                self,
                "Farois",
                f"{exc}\nRésultat incertain : si la requête a atteint le serveur, "
                "l'annulation a pu être enregistrée. Actualisez l'historique avant "
                "de relancer (une annulation déjà faite sera refusée).",
            )

        def _confirm_force(self, conflict, transaction=False):
            report = conflict.report if isinstance(conflict.report, dict) else {}
            # Modification : ses conflits ; transaction : rapport du membre en conflit.
            shown = report.get("conflicts") or report.get("changes")
            if shown:
                details = json.dumps(shown, ensure_ascii=False, indent=2, default=str)
            else:
                detail = conflict.detail if isinstance(conflict.detail, dict) else {}
                engine = str(detail.get("engine") or "")
                details = engine if engine not in str(conflict) else ""
            consequence = "Les valeurs actuelles en conflit seront écrasées."
            if transaction:
                consequence += (
                    " Les objets créés par cette transaction seront supprimés même "
                    "s'ils ont été modifiés ou référencés depuis ; des suppressions "
                    "en cascade sont possibles."
                )
            text = "\n".join(part for part in (str(conflict), details) if part)
            return (
                QMessageBox.question(
                    self,
                    "Farois — Conflit",
                    f"{text}\n\nForcer l'annulation (FORCE) ? {consequence}",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                == QMessageBox.StandardButton.Yes
            )

        def dispose(self):
            self._invalidate_history_request()
            sync = getattr(self, "_bridge_sync", None)
            if sync is not None:
                sync.dispose()
            bridge_timer = getattr(self, "bridge_timer", None)
            if bridge_timer is not None and not sip.isdeleted(bridge_timer):
                bridge_timer.stop()
            search_timer = getattr(self, "search_timer", None)
            if search_timer is not None and not sip.isdeleted(search_timer):
                search_timer.stop()
            self._signals.dispose()
            timer = getattr(self, "refresh_timer", None)
            if timer is not None and not sip.isdeleted(timer):
                timer.stop()
            self.repository = None
            self._source_layer = None
            self._connected_selection_layer = None

else:

    class FaroisAuditDock:
        def __init__(self, *args, **kwargs):
            raise RuntimeError(
                "Les bindings QGIS sont nécessaires pour afficher le panneau."
            )
