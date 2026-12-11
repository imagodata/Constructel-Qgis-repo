# -*- coding: utf-8 -*-
"""
Constructel Bridge - Wizard d'onboarding.

Affiche apres la premiere connexion reussie:
  Page 1: Creation / confirmation du profil utilisateur
  Page 2: Plugins recommandes (facultatifs) avec bouton d'installation
  Page 3: Configuration QGIS Resource Sharing (repo Constructel)
  Page 4: Resume et finalisation

Utilisable aussi SANS connexion a la base Farois (check-in hors connexion,
spec 2026-11-12 § 6.6) : sans profil, la page 1 (la seule qui ecrit via
db_conn) n'est pas enregistree et le resume indique que le profil sera
disponible une fois connecte.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
from typing import Optional

from qgis.PyQt.QtCore import Qt, QCoreApplication
from qgis.PyQt.QtGui import QCursor, QFont
from qgis.PyQt.QtWidgets import (
    QApplication,
    QCheckBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from qgis.core import Qgis, QgsApplication, QgsMessageLog, QgsSettings
import qgis.utils as qu
from qgis.utils import loadPlugin, startPlugin

from .i18n import tr

TAG = "Constructel Bridge"

# ---------------------------------------------------------------------------
# Catalogue des plugins recommandes
# ---------------------------------------------------------------------------
_QGIS3_RECOMMENDED_PLUGINS = [
    {
        "id": "nominatim_locator_filter",
        "name": "Nominatim Locator Filter",
        "desc_key": "plugin.nominatim.desc",
    },
    {
        "id": "filter_mate",
        "name": "FilterMate",
        "desc_key": "plugin.filtermate.desc",
    },
    {
        "id": "qfieldsync",
        "name": "QField Sync",
        "desc_key": "plugin.qfieldsync.desc",
    },
    {
        "id": "qgis_resource_sharing",
        "name": "QGIS Resource Sharing",
        "desc_key": "plugin.resource_sharing.desc",
    },
    {
        "id": "StreetViewPro",
        "name": "StreetView Pro",
        "desc_key": "plugin.streetview.desc",
    },
    {
        "id": "plugin_reloader",
        "name": "Plugin Reloader",
        "desc_key": "plugin.reloader.desc",
    },
]


def recommended_plugins(qgis_version_int=None) -> list[dict]:
    """Catalogue compatible avec la version de QGIS du poste.

    GeoCoding et Street View declarent QGIS 4 dans le depot officiel.
    Resource Sharing 1.2.0 est limite a QGIS 3 ; les collections Processing
    sont accessibles dans les Ressources du Bridge (pas les SVG/QML).
    """
    if qgis_version_int is None:
        qgis_version_int = Qgis.QGIS_VERSION_INT
    plugins = [dict(plugin) for plugin in _QGIS3_RECOMMENDED_PLUGINS]
    if qgis_version_int < 40000:
        return plugins
    replacements = {
        "nominatim_locator_filter": {
            "id": "GeoCoding", "name": "GeoCoding", "desc_key": "plugin.geocoding.desc",
        },
        "StreetViewPro": {
            "id": "StreetView", "name": "Street View", "desc_key": "plugin.streetview_qgis4.desc",
        },
    }
    return [replacements.get(plugin["id"], plugin) for plugin in plugins
            if plugin["id"] != "qgis_resource_sharing"]


RECOMMENDED_PLUGINS = recommended_plugins()

RESOURCE_SHARING_REPO_NAME = "Constructel"
RESOURCE_SHARING_REPO_URL = os.environ.get(
    "CONSTRUCTEL_RESOURCE_REPO_URL", "http://192.168.160.31:9080/"
)

# FilterMate favorites_sharing — Constructel git smart-HTTP server, exposed on port 9080 under /git/ (9081/9082 are filtered by the network firewall).
# The bare repo at server root holds the resource-repo tree; collection layout:
#   collections/<target_collection>/filter_mate/favorites/*.fmfav-pack.json
FILTERMATE_REPO_NAME = "Constructel"
FILTERMATE_REPO_GIT_URL = os.environ.get(
    "CONSTRUCTEL_FILTERMATE_GIT_URL", "http://192.168.160.31:9080/git/"
)
FILTERMATE_REPO_BRANCH = os.environ.get("CONSTRUCTEL_FILTERMATE_BRANCH", "master")
FILTERMATE_TARGET_COLLECTION = os.environ.get(
    "CONSTRUCTEL_FILTERMATE_COLLECTION", "filtermate"
)


# =========================================================================
# Installation / activation d'un plugin (unique chemin : assistant + Diagnostic)
# =========================================================================
class PluginInstallerUnavailable(ImportError):
    """pyplugin_installer (installeur de QGIS) est introuvable."""


class PluginInstallerSession:
    """Installeur de QGIS partage par un lot de plugins : le cache des depots
    (``fetchAvailablePlugins(False)``) est charge paresseusement, AU PLUS UNE
    FOIS, au premier besoin (T7-I1). Hors Internet ou avec un depot en erreur,
    N plugins absents ne coutent donc qu'un seul fetch bloquant."""

    def __init__(self):
        self._installer = None

    def installer(self):
        if self._installer is None:
            try:
                from pyplugin_installer import instance as plugin_installer_instance
            except ImportError as exc:
                raise PluginInstallerUnavailable(str(exc)) from exc
            installer = plugin_installer_instance()
            installer.fetchAvailablePlugins(False)
            self._installer = installer
        return self._installer


def install_or_activate_plugin(pid: str, upgrade: bool = False, session=None) -> str:
    """Rend le plugin *pid* disponible et actif ; leve en cas d'echec.

    Retour : "active" (deja actif), "activated" (installe mais inactif :
    loadPlugin + startPlugin), "installed" (absent : installPlugin) ou
    "updated" (installe, reinstalle car *upgrade*). Un startPlugin qui rend
    False leve RuntimeError (l'appelant affiche l'erreur de ce plugin).

    Seul chemin d'installation du plugin : ``_install_selected_plugins`` et le
    Diagnostic l'appellent. *session* (``PluginInstallerSession``) partage le
    fetch du cache de l'installeur entre les plugins d'un meme lot ; sans
    session, un fetch par appel. Un plugin deja present n'a pas besoin de
    l'installeur (donc ni fetch ni reseau).

    installPlugin signale souvent son echec par une boite de dialogue sans
    lever : le plugin doit ensuite figurer dans qgis.utils.available_plugins
    (relu a chaud), sinon RuntimeError.

    Un plugin active ou installe PUIS demarre est memorise active
    (PythonPlugins/<pid>), comme le fait le gestionnaire d'extensions de
    QGIS : sinon il redevient desactive au prochain lancement (T8-I2).
    """
    installed = pid in qu.available_plugins
    if installed and not upgrade:
        if pid in qu.active_plugins:
            return "active"
        loadPlugin(pid)
        if not startPlugin(pid):
            # Demarrage refuse (relecture finale M4) : un echec, jamais
            # "activated" ; PythonPlugins/<pid> n'est pas ecrit.
            raise RuntimeError(f"demarrage refuse : startPlugin({pid}) a echoue")
        _remember_enabled(pid)
        return "activated"

    (session or PluginInstallerSession()).installer().installPlugin(pid)
    if pid not in qu.available_plugins:
        raise RuntimeError(f"installation non confirmee : {pid} absent des extensions disponibles")
    if not installed and pid in qu.active_plugins:
        _remember_enabled(pid)
    return "updated" if installed else "installed"


def _remember_enabled(pid: str) -> None:
    QgsSettings().setValue(f"PythonPlugins/{pid}", True)


# =========================================================================
# Partages Constructel : Resource Sharing et FilterMate (assistant ET page
# Check-in de l'accueil 2.0, spec 2026-11-18 § 6.4). Fonctions de module :
# aucune dependance aux pages de l'assistant ni a ``_actions_done``.
# =========================================================================
def _log(message: str, level=Qgis.MessageLevel.Info) -> None:
    QgsMessageLog.logMessage(message, TAG, level=level)


def _plugin_present(pid: str) -> bool:
    """Extension disponible ou active dans cette session QGIS."""
    return pid in qu.available_plugins or pid in qu.active_plugins


def _resource_sharing_groups(settings) -> list:
    base = "ResourceSharing/repositories"
    settings.beginGroup(base)
    groups = settings.childGroups()
    settings.endGroup()
    return groups


def _resource_sharing_repos(settings) -> tuple:
    """Lecture commune au constat et a « Configurer » (une seule regle) :
    (groupe portant l'URL Constructel ou None, groupe nomme « Constructel »
    ou None, plus grand index numerique ou -1). Un depot a l'URL Constructel
    compte quel que soit son nom ; un depot « Constructel » a une autre URL
    est a corriger."""
    base = "ResourceSharing/repositories"
    with_url, named, max_index = None, None, -1
    for group in _resource_sharing_groups(settings):
        try:
            max_index = max(max_index, int(group))
        except ValueError:
            pass
        name = settings.value(f"{base}/{group}/name", "")
        url = settings.value(f"{base}/{group}/url", "")
        if url == RESOURCE_SHARING_REPO_URL and with_url is None:
            with_url = group
        elif name == RESOURCE_SHARING_REPO_NAME and named is None:
            named = group
    return with_url, named, max_index


def resource_sharing_configured(settings=None) -> Optional[bool]:
    """Depot Resource Sharing Constructel configure (un depot a l'URL
    Constructel, quel que soit son nom) ? Meme regle que
    ``configure_resource_sharing``, qui finit toujours dans un etat accepte
    ici. ``None`` si l'extension n'est ni disponible ni active. Lecture des
    seuls reglages ``ResourceSharing/repositories`` : ni reseau, ni etat
    interne de l'extension."""
    if Qgis.QGIS_VERSION_INT >= 40000 or not _plugin_present("qgis_resource_sharing"):
        return None
    settings = settings if settings is not None else QgsSettings()
    return _resource_sharing_repos(settings)[0] is not None


def configure_resource_sharing(settings=None) -> str:
    """Ajoute le depot Resource Sharing « Constructel », ou corrige l'URL du
    depot de ce nom ; rien si un depot a deja l'URL Constructel. Rend le
    message traduit de ce qui a ete fait."""
    if not _plugin_present("qgis_resource_sharing"):
        return tr("onboard.action.rs_not_installed")

    settings = settings if settings is not None else QgsSettings()
    base = "ResourceSharing/repositories"
    with_url, named, max_index = _resource_sharing_repos(settings)
    if with_url is not None:
        return tr("onboard.action.rs_exists", name=RESOURCE_SHARING_REPO_NAME)
    if named is not None:
        settings.setValue(f"{base}/{named}/url", RESOURCE_SHARING_REPO_URL)
        return tr("onboard.action.rs_updated",
                  name=RESOURCE_SHARING_REPO_NAME, url=RESOURCE_SHARING_REPO_URL)

    new_index = max_index + 1
    settings.setValue(f"{base}/{new_index}/name", RESOURCE_SHARING_REPO_NAME)
    settings.setValue(f"{base}/{new_index}/url", RESOURCE_SHARING_REPO_URL)
    settings.setValue(f"{base}/{new_index}/auth_cfg", "")
    _log(f"Resource Sharing: repo added (index={new_index})")
    return tr("onboard.action.rs_added", name=RESOURCE_SHARING_REPO_NAME, url=RESOURCE_SHARING_REPO_URL)


def _filtermate_config_path() -> str:
    return os.path.join(QgsApplication.qgisSettingsDirPath(), "FilterMate", "config.json")


def _fm_unwrap(raw):
    if isinstance(raw, dict) and "value" in raw:
        return raw["value"]
    return raw


def _fm_wrap(existing, value):
    # Preserve sibling metadata (description, choices, ...) if present.
    if isinstance(existing, dict) and "value" in existing:
        existing["value"] = value
        return existing
    return {"value": value}


def _filtermate_repo_via_api() -> Optional[bool]:
    """Depot « Constructel » connu de l'API FilterMate ; None si l'API est
    indisponible (le JSON prend le relais, comme a la configuration)."""
    try:
        from filter_mate.extensions.registry import get_extension_registry
        from filter_mate.extensions.favorites_sharing.remote_repo_manager import RemoteRepoManager

        ext = get_extension_registry().get_extension("favorites_sharing")
        if ext is None:
            return None
        return RemoteRepoManager(ext).get_by_name(FILTERMATE_REPO_NAME) is not None
    except Exception:  # noqa: BLE001 -- API absente ou changee : repli sur le JSON
        return None


def _filtermate_repo_via_json() -> bool:
    config_path = _filtermate_config_path()
    if not os.path.exists(config_path):
        return False
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f) or {}
        repos = _fm_unwrap(config["EXTENSIONS"]["favorites_sharing"]["remote_repos"]) or []
    except Exception:  # noqa: BLE001 -- illisible ou sans la cle : pas configure
        return False
    return isinstance(repos, list) and any(
        isinstance(r, dict) and r.get("name") == FILTERMATE_REPO_NAME for r in repos
    )


def filtermate_configured() -> Optional[bool]:
    """Depot de favoris FilterMate « Constructel » configure ? ``None`` si
    FilterMate n'est ni disponible ni actif. API de FilterMate, a defaut le
    JSON de sa configuration (memes chemins que la configuration) ; aucun
    acces reseau."""
    if not _plugin_present("filter_mate"):
        return None
    via_api = _filtermate_repo_via_api()
    return via_api if via_api is not None else _filtermate_repo_via_json()


def _ensure_filtermate_git_binary(actions: list, log, progress=None) -> str:
    sys_git = shutil.which("git")
    if sys_git:
        actions.append(tr("onboard.action.fm_git_system", path=sys_git))
        return sys_git

    profile_tools = os.path.join(
        QgsApplication.qgisSettingsDirPath(), "FilterMate", "tools"
    )
    portable_exe = os.path.join(profile_tools, "PortableGit", "cmd", "git.exe")
    if os.path.isfile(portable_exe):
        actions.append(tr("onboard.action.fm_git_portable_existing", path=portable_exe))
        return portable_exe

    if platform.system() != "Windows":
        actions.append(tr("onboard.action.fm_git_missing_unix"))
        return ""

    try:
        from filter_mate.extensions.favorites_sharing.portable_git_installer import (
            download_and_install,
            is_supported_platform,
        )
    except Exception as exc:
        actions.append(tr("onboard.action.fm_git_installer_missing", error=exc))
        log(f"FilterMate portable_git_installer import error: {exc}", Qgis.MessageLevel.Warning)
        return ""

    if not is_supported_platform():
        actions.append(tr("onboard.action.fm_git_unsupported"))
        return ""

    def _show(text: str) -> None:
        if progress is not None:
            progress(text)

    QApplication.setOverrideCursor(QCursor(Qt.CursorShape.WaitCursor))
    try:
        os.makedirs(profile_tools, exist_ok=True)
        _show(tr("onboard.action.fm_git_downloading"))
        QCoreApplication.processEvents()

        def _progress(downloaded: int, total):
            if total:
                pct = max(0, min(100, int(downloaded * 100 / total)))
                _show(tr("onboard.action.fm_git_downloading_pct", pct=pct))
            QCoreApplication.processEvents()

        result = download_and_install(profile_tools, progress_callback=_progress)
        actions.append(tr("onboard.action.fm_git_installed", path=result.git_executable))
        log(f"Portable git installed: {result.git_executable}")
        return result.git_executable
    except Exception as exc:
        actions.append(tr("onboard.action.fm_git_install_failed", error=exc))
        log(f"Portable git install failed: {exc}", Qgis.MessageLevel.Warning)
        return ""
    finally:
        QApplication.restoreOverrideCursor()


def filtermate_sharing_actions(log=_log, progress=None) -> list:
    """Configure le depot de favoris FilterMate « Constructel » (API de
    FilterMate, a defaut son JSON) ; rend les messages traduits de ce qui a
    ete fait, dans l'ordre. *log(message, niveau)* : journal ; *progress(texte)* :
    avancement du telechargement de git portable (optionnel)."""
    if not _plugin_present("filter_mate"):
        return [tr("onboard.action.fm_not_installed")]

    actions: list = []
    git_binary = _ensure_filtermate_git_binary(actions, log, progress)

    new_entry = {
        "name": FILTERMATE_REPO_NAME,
        "git_url": FILTERMATE_REPO_GIT_URL,
        "branch": FILTERMATE_REPO_BRANCH,
        "local_clone": "",
        "target_collection": FILTERMATE_TARGET_COLLECTION,
        "is_default": True,
        "authcfg_id": "",
        "auth_header": "",
    }

    if not _configure_filtermate_via_api(new_entry, git_binary, actions, log):
        _configure_filtermate_via_json(new_entry, git_binary, actions, log)
    return actions


def configure_filtermate_sharing(log=_log) -> str:
    """Comme ``filtermate_sharing_actions`` ; messages reunis, un par ligne."""
    return "\n".join(filtermate_sharing_actions(log))


def _configure_filtermate_via_api(entry: dict, git_binary: str, actions: list, log) -> bool:
    try:
        from filter_mate.extensions.registry import get_extension_registry
        from filter_mate.extensions.favorites_sharing.remote_repo_manager import (
            RemoteRepo,
            RemoteRepoManager,
        )
    except Exception as exc:
        log(f"FilterMate API import failed, falling back to JSON: {exc}", Qgis.MessageLevel.Info)
        return False

    try:
        registry = get_extension_registry()
        ext = registry.get_extension("favorites_sharing")
        if ext is None:
            log(
                "FilterMate registry returned no 'favorites_sharing' extension; falling back to JSON",
                Qgis.MessageLevel.Info,
            )
            return False

        if git_binary:
            ext.set_config("git_binary_path", git_binary)

        manager = RemoteRepoManager(ext)
        repos = list(manager.list_repos())
        existing = manager.get_by_name(FILTERMATE_REPO_NAME)
        if existing is not None:
            repos = [r for r in repos if r.name != FILTERMATE_REPO_NAME]
            action_msg = tr("onboard.action.fm_updated", url=FILTERMATE_REPO_GIT_URL)
        else:
            action_msg = tr("onboard.action.fm_added", url=FILTERMATE_REPO_GIT_URL)

        for r in repos:
            if getattr(r, "is_default", False):
                r.is_default = False

        new_repo = RemoteRepo.from_config_entry(entry)
        if new_repo is None:
            log("RemoteRepo.from_config_entry returned None; falling back to JSON", Qgis.MessageLevel.Warning)
            return False
        repos.append(new_repo)

        if not manager.save_repos(repos):
            log("RemoteRepoManager.save_repos returned False; falling back to JSON", Qgis.MessageLevel.Warning)
            return False

        actions.append(action_msg)
        log(f"FilterMate sharing configured via API: {FILTERMATE_REPO_GIT_URL}")
        return True
    except Exception as exc:
        log(f"FilterMate API configure failed, falling back to JSON: {exc}", Qgis.MessageLevel.Warning)
        return False


def _configure_filtermate_via_json(entry: dict, git_binary: str, actions: list, log) -> None:
    config_path = _filtermate_config_path()

    config: dict = {}
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f) or {}
        except Exception as exc:
            actions.append(tr("onboard.action.fm_read_error", error=exc))
            log(f"FilterMate config read error: {exc}", Qgis.MessageLevel.Warning)
            return

    extensions = config.setdefault("EXTENSIONS", {})
    fs = extensions.setdefault("favorites_sharing", {})

    # FilterMate stores each config value wrapped as {"value": <data>, ...metadata}.
    # We must read from / write to that wrapper, not the raw key, otherwise
    # FilterMate's get_config() returns the schema default and the repo
    # appears unconfigured.
    repos_wrapped = fs.get("remote_repos")
    repos = _fm_unwrap(repos_wrapped) or []
    if not isinstance(repos, list):
        actions.append(
            tr("onboard.action.fm_read_error",
               error="EXTENSIONS.favorites_sharing.remote_repos n'est pas une liste")
        )
        return

    if git_binary:
        fs["git_binary_path"] = _fm_wrap(fs.get("git_binary_path"), git_binary)

    existing = next(
        (r for r in repos if isinstance(r, dict) and r.get("name") == FILTERMATE_REPO_NAME),
        None,
    )
    if existing is None:
        for r in repos:
            if isinstance(r, dict) and r.get("is_default"):
                r["is_default"] = False
        repos.append(entry)
        action_msg = tr("onboard.action.fm_added", url=FILTERMATE_REPO_GIT_URL)
    else:
        existing.update(entry)
        for r in repos:
            if isinstance(r, dict) and r is not existing and r.get("is_default"):
                r["is_default"] = False
        action_msg = tr("onboard.action.fm_updated", url=FILTERMATE_REPO_GIT_URL)

    fs["remote_repos"] = _fm_wrap(repos_wrapped, repos)

    try:
        os.makedirs(os.path.dirname(config_path), exist_ok=True)
        tmp_path = config_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, config_path)
    except Exception as exc:
        actions.append(tr("onboard.action.fm_write_error", error=exc))
        log(f"FilterMate config write error: {exc}", Qgis.MessageLevel.Warning)
        return

    actions.append(action_msg)
    actions.append(tr("onboard.action.fm_restart_needed"))
    log(f"FilterMate sharing configured via JSON (restart needed): {FILTERMATE_REPO_GIT_URL}")



# =========================================================================
# Page 1 — Profil utilisateur
# =========================================================================
class UserProfilePage(QWizardPage):

    _EMAIL_DOMAIN = "constructel.be"  # overridden in __init__ from credentials

    def __init__(self, username: str, user_id: str, is_new: bool, parent=None, email_domain: str = ""):
        super().__init__(parent)
        if email_domain:
            self._EMAIL_DOMAIN = email_domain
        self.setTitle(tr("onboard.user.title"))
        self.setSubTitle(tr("onboard.user.subtitle"))

        # Track whether the user has manually edited the email
        self._email_manual = False

        layout = QVBoxLayout(self)

        if is_new:
            info = QLabel(tr("onboard.user.welcome_new"))
        else:
            info = QLabel(tr("onboard.user.welcome_back"))
        info.setWordWrap(True)
        layout.addWidget(info)

        form = QFormLayout()

        self._username_edit = QLineEdit(username)
        self._username_edit.setReadOnly(True)
        form.addRow(tr("onboard.user.field_id"), self._username_edit)

        # Split PascalCase username (e.g. "SimonDucourneau" -> "Simon", "Ducourneau")
        parts = re.findall(r'[A-Z][a-z]*|[a-z]+', username)
        if len(parts) >= 2:
            default_first = parts[0]
            default_last = " ".join(parts[1:])
        else:
            default_first = ""
            default_last = username

        self._firstname_edit = QLineEdit()
        self._firstname_edit.setPlaceholderText(tr("onboard.user.field_firstname_hint"))
        self.registerField("first_name", self._firstname_edit)
        self._firstname_edit.setText(default_first)
        form.addRow(tr("onboard.user.field_firstname"), self._firstname_edit)

        self._lastname_edit = QLineEdit()
        self._lastname_edit.setPlaceholderText(tr("onboard.user.field_lastname_hint"))
        self.registerField("last_name", self._lastname_edit)
        self._lastname_edit.setText(default_last)
        form.addRow(tr("onboard.user.field_lastname"), self._lastname_edit)

        self._email_edit = QLineEdit()
        self._email_edit.setPlaceholderText(tr("onboard.user.field_email_hint"))
        self.registerField("email", self._email_edit)
        self._email_edit.setText(self._build_email(username))
        form.addRow(tr("onboard.user.field_email"), self._email_edit)

        layout.addLayout(form)

        # Connect signals: firstname/lastname changes update email automatically
        self._firstname_edit.textChanged.connect(self._sync_email)
        self._lastname_edit.textChanged.connect(self._sync_email)
        self._email_edit.textEdited.connect(self._on_email_edited)

        # Notify wizard when completeness changes
        self._lastname_edit.textChanged.connect(self.completeChanged)
        self._email_edit.textChanged.connect(self.completeChanged)

        note = QLabel(tr("onboard.user.note"))
        note.setWordWrap(True)
        layout.addWidget(note)

    def _build_email(self, *_) -> str:
        """Build email from firstnamelastname (lowercase, no dots, no spaces)."""
        first = self._firstname_edit.text().strip() if hasattr(self, "_firstname_edit") else ""
        last = self._lastname_edit.text().strip() if hasattr(self, "_lastname_edit") else ""
        local = f"{first}{last}" if first or last else "user"
        # Lowercase, remove spaces
        local = local.lower().replace(" ", "")
        return f"{local}@{self._EMAIL_DOMAIN}"

    def _sync_email(self):
        """Auto-update email when name fields change (unless user edited manually)."""
        if not self._email_manual:
            self._email_edit.setText(self._build_email())

    def _on_email_edited(self):
        """Mark email as manually edited so auto-sync stops."""
        self._email_manual = True

    def isComplete(self) -> bool:
        """Page is complete when last_name and email are filled."""
        return bool(self._lastname_edit.text().strip() and self._email_edit.text().strip())


# =========================================================================
# Page 2 — Plugins recommandes
# =========================================================================
class PluginBundlePage(QWizardPage):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTitle(tr("onboard.plugins.title"))
        self.setSubTitle(tr("onboard.plugins.subtitle"))

        page_layout = QVBoxLayout(self)
        self._checkboxes: dict[str, QCheckBox] = {}

        # Scrollable container for the plugin list
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(4)
        layout.setContentsMargins(0, 0, 0, 0)

        installed = set(qu.available_plugins)

        for plugin in RECOMMENDED_PLUGINS:
            pid = plugin["id"]
            already = pid in installed
            active = pid in qu.active_plugins

            group = QGroupBox()
            group_layout = QVBoxLayout(group)
            group_layout.setContentsMargins(6, 4, 6, 4)
            group_layout.setSpacing(2)

            cb = QCheckBox(plugin["name"])
            cb.setFont(QFont(cb.font().family(), cb.font().pointSize(), QFont.Weight.Bold))
            if already and active:
                cb.setChecked(False)
                cb.setEnabled(False)
                cb.setText(tr("onboard.plugins.already_active", name=plugin["name"]))
            elif already:
                cb.setChecked(True)
                cb.setText(tr("onboard.plugins.installed_inactive", name=plugin["name"]))
            else:
                cb.setChecked(True)
            self._checkboxes[pid] = cb
            group_layout.addWidget(cb)

            desc = QLabel(tr(plugin["desc_key"]))
            desc.setWordWrap(True)
            desc.setStyleSheet("color: #555; margin-left: 20px;")
            group_layout.addWidget(desc)

            layout.addWidget(group)

        layout.addStretch()
        scroll.setWidget(container)
        page_layout.addWidget(scroll)

        note_key = (
            "onboard.plugins.note_qgis4" if Qgis.QGIS_VERSION_INT >= 40000
            else "onboard.plugins.note"
        )
        note = QLabel(tr(note_key))
        note.setWordWrap(True)
        page_layout.addWidget(note)

    def get_selected_plugins(self) -> list[str]:
        return [pid for pid, cb in self._checkboxes.items() if cb.isChecked()]


# =========================================================================
# Page 3 — QGIS Resource Sharing
# =========================================================================
class ResourceSharingPage(QWizardPage):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTitle(tr("onboard.rs.title"))
        self.setSubTitle(tr("onboard.rs.subtitle"))

        layout = QVBoxLayout(self)

        self._rs_installed = "qgis_resource_sharing" in qu.available_plugins

        if self._rs_installed:
            info = QLabel(tr("onboard.rs.installed"))
        else:
            info = QLabel(tr("onboard.rs.not_installed"))
        info.setWordWrap(True)
        layout.addWidget(info)

        form = QFormLayout()

        self._repo_name = QLineEdit(RESOURCE_SHARING_REPO_NAME)
        self._repo_name.setReadOnly(True)
        form.addRow(tr("onboard.rs.repo_name"), self._repo_name)

        self._repo_url = QLineEdit(RESOURCE_SHARING_REPO_URL)
        self._repo_url.setReadOnly(True)
        form.addRow(tr("onboard.rs.repo_url"), self._repo_url)

        layout.addLayout(form)

        self._cb_configure = QCheckBox(tr("onboard.rs.auto_configure"))
        self._cb_configure.setChecked(self._rs_installed)
        self._cb_configure.setEnabled(self._rs_installed)
        layout.addWidget(self._cb_configure)

        desc = QLabel(tr("onboard.rs.note"))
        desc.setWordWrap(True)
        layout.addWidget(desc)

        layout.addStretch()

    def should_configure(self) -> bool:
        return self._cb_configure.isChecked()


# =========================================================================
# Page 4 — Partage FilterMate (favoris via git Constructel)
# =========================================================================
class FilterMateSharingPage(QWizardPage):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTitle(tr("onboard.fm.title"))
        self.setSubTitle(tr("onboard.fm.subtitle"))

        layout = QVBoxLayout(self)

        self._fm_installed = "filter_mate" in qu.available_plugins
        info = QLabel(
            tr("onboard.fm.installed") if self._fm_installed
            else tr("onboard.fm.not_installed")
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        form = QFormLayout()

        self._repo_name = QLineEdit(FILTERMATE_REPO_NAME)
        self._repo_name.setReadOnly(True)
        form.addRow(tr("onboard.fm.repo_name"), self._repo_name)

        self._repo_url = QLineEdit(FILTERMATE_REPO_GIT_URL)
        self._repo_url.setReadOnly(True)
        form.addRow(tr("onboard.fm.repo_url"), self._repo_url)

        self._branch = QLineEdit(FILTERMATE_REPO_BRANCH)
        self._branch.setReadOnly(True)
        form.addRow(tr("onboard.fm.branch"), self._branch)

        self._collection = QLineEdit(FILTERMATE_TARGET_COLLECTION)
        self._collection.setReadOnly(True)
        form.addRow(tr("onboard.fm.collection"), self._collection)

        layout.addLayout(form)

        self._cb_configure = QCheckBox(tr("onboard.fm.auto_configure"))
        self._cb_configure.setChecked(self._fm_installed)
        self._cb_configure.setEnabled(self._fm_installed)
        layout.addWidget(self._cb_configure)

        desc = QLabel(tr("onboard.fm.note"))
        desc.setWordWrap(True)
        layout.addWidget(desc)

        layout.addStretch()

    def should_configure(self) -> bool:
        return self._cb_configure.isChecked()


# =========================================================================
# Page 5 — Services externes (WMTS / XYZ / WFS)
# =========================================================================

# Catalogue des flux externes — type affiché, nom, clé de traduction description
EXTERNAL_SERVICES_CATALOG = [
    {
        "type": "XYZ",
        "name": "Google Streetview Coverage",
        "desc_key": "service.streetview.desc",
    },
    {
        "type": "WMTS",
        "name": "WMTS UrbIS Bruxelles",
        "desc_key": "service.urbis_wmts.desc",
    },
    {
        "type": "WMTS",
        "name": "WMTS NGI CartoWeb Belgique",
        "desc_key": "service.cartoweb.desc",
    },
    {
        "type": "WFS",
        "name": "WFS Cadastre UrbIS Bruxelles",
        "desc_key": "service.urbis_wfs.desc",
    },
]


class ExternalServicesPage(QWizardPage):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTitle(tr("onboard.services.title"))
        self.setSubTitle(tr("onboard.services.subtitle"))

        layout = QVBoxLayout(self)

        for svc in EXTERNAL_SERVICES_CATALOG:
            group = QGroupBox()
            group_layout = QVBoxLayout(group)

            # En-tête : badge type + nom
            header = QHBoxLayout()
            badge = QLabel(f"<b>{svc['type']}</b>")
            badge.setStyleSheet(
                "background-color: #3574b0; color: white; padding: 2px 8px;"
                "border-radius: 3px; font-size: 11px;"
            )
            badge.setFixedWidth(50)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name_label = QLabel(f"<b>{svc['name']}</b>")
            header.addWidget(badge)
            header.addWidget(name_label)
            header.addStretch()
            group_layout.addLayout(header)

            desc = QLabel(tr(svc["desc_key"]))
            desc.setWordWrap(True)
            desc.setStyleSheet("color: #555; margin-left: 20px;")
            group_layout.addWidget(desc)

            layout.addWidget(group)

        layout.addStretch()

        note = QLabel(tr("onboard.services.note"))
        note.setWordWrap(True)
        layout.addWidget(note)


# =========================================================================
# Page 5 — Resume
# =========================================================================
class SummaryPage(QWizardPage):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTitle(tr("onboard.summary.title"))
        self.setSubTitle(tr("onboard.summary.subtitle"))
        self._layout = QVBoxLayout(self)
        self._summary_label = QLabel()
        self._summary_label.setWordWrap(True)
        self._layout.addWidget(self._summary_label)
        self._layout.addStretch()

    def set_summary(self, text: str):
        self._summary_label.setText(text)


# =========================================================================
# Wizard principal
# =========================================================================
class OnboardingWizard(QWizard):

    PAGE_USER = 0
    PAGE_PLUGINS = 1
    PAGE_RESOURCE_SHARING = 2
    PAGE_FILTERMATE = 3
    PAGE_SERVICES = 4
    PAGE_SUMMARY = 5

    def __init__(
        self,
        parent,
        username: str,
        user_id: str,
        is_new_user: bool,
        db_conn=None,
        email_domain: str = "",
        include_profile: bool = True,
    ):
        super().__init__(parent)
        self.setWindowTitle(tr("wizard.title"))
        self.setMinimumWidth(600)
        self.setMinimumHeight(500)
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)

        self._username = username
        self._user_id = user_id
        self._db_conn = db_conn
        self._include_profile = include_profile
        self._actions_done: list[str] = []

        # Hors connexion : pas de page Profil (elle ecrit via db_conn).
        self._page_user = (
            UserProfilePage(username, user_id, is_new_user, email_domain=email_domain)
            if include_profile else None
        )
        self._page_plugins = PluginBundlePage()
        self._page_rs = ResourceSharingPage() if Qgis.QGIS_VERSION_INT < 40000 else None
        self._page_fm = FilterMateSharingPage()
        self._page_services = ExternalServicesPage()
        self._page_summary = SummaryPage()

        if include_profile:
            self.setPage(self.PAGE_USER, self._page_user)
        else:
            self.setStartId(self.PAGE_PLUGINS)
        self.setPage(self.PAGE_PLUGINS, self._page_plugins)
        if self._page_rs is not None:
            self.setPage(self.PAGE_RESOURCE_SHARING, self._page_rs)
        self.setPage(self.PAGE_FILTERMATE, self._page_fm)
        self.setPage(self.PAGE_SERVICES, self._page_services)
        self.setPage(self.PAGE_SUMMARY, self._page_summary)

        self.currentIdChanged.connect(self._on_page_changed)

    def _on_page_changed(self, page_id: int):
        if page_id == self.PAGE_SUMMARY:
            self._execute_actions()

    def _execute_actions(self):
        self._actions_done.clear()

        self._update_user_profile()
        self._install_selected_plugins()

        if self._page_rs is not None and self._page_rs.should_configure():
            self._configure_resource_sharing()

        if self._page_fm.should_configure():
            self._configure_filtermate_sharing()

        # Hors connexion le profil reste a faire : on ne marque pas l'assistant
        # termine, sinon la premiere connexion sauterait la page Profil.
        if self._include_profile:
            QgsSettings().setValue("constructel_bridge/onboarding_done", True)
            self._actions_done.append(tr("onboard.action.onboarding_done"))

        summary = tr("onboard.summary.header")
        for action in self._actions_done:
            summary += f"<li>{action}</li>"
        summary += tr("onboard.summary.footer")
        self._page_summary.set_summary(summary)

    def _update_user_profile(self):
        if not self._include_profile:
            self._actions_done.append(tr("onboard.action.profile_offline"))
            return

        if not self._db_conn or self._db_conn.closed:
            return

        first_name = self._page_user._firstname_edit.text().strip()
        last_name = self._page_user._lastname_edit.text().strip()
        email = self._page_user._email_edit.text().strip()

        if not last_name or not email:
            return

        cur = self._db_conn.cursor()
        try:
            cur.execute(
                """
                UPDATE ref.users
                SET last_name = %s,
                    first_name = NULLIF(%s, ''),
                    email = %s,
                    last_login = NOW()
                WHERE username = %s
                """,
                (last_name, first_name, email, self._username),
            )
            self._actions_done.append(
                tr("onboard.action.profile_updated",
                   first_name=first_name, last_name=last_name, email=email)
            )
            self._log(f"Profile updated: {self._username}")
        except Exception as exc:
            self._actions_done.append(tr("onboard.action.profile_error", error=exc))
            self._log(f"Profile update error: {exc}", Qgis.MessageLevel.Warning)
        finally:
            cur.close()

    def _install_selected_plugins(self):
        selected = self._page_plugins.get_selected_plugins()
        if not selected:
            self._actions_done.append(tr("onboard.action.no_plugins"))
            return

        installer_reported = False
        session = PluginInstallerSession()
        for pid in selected:
            try:
                outcome = install_or_activate_plugin(pid, session=session)
            except PluginInstallerUnavailable as exc:
                # Installeur de QGIS indisponible : un seul message, les
                # plugins deja installes continuent d'etre actives.
                if not installer_reported:
                    installer_reported = True
                    self._actions_done.append(
                        tr("onboard.action.installer_unavailable", error=exc)
                    )
                    self._log(f"pyplugin_installer unavailable: {exc}", Qgis.MessageLevel.Warning)
            except Exception as exc:
                self._actions_done.append(tr("onboard.action.plugin_error", pid=pid, error=exc))
                self._log(f"Plugin error {pid}: {exc}", Qgis.MessageLevel.Warning)
            else:
                if outcome == "activated":
                    self._actions_done.append(tr("onboard.action.plugin_activated", pid=pid))
                    self._log(f"Plugin activated: {pid}")
                elif outcome != "active":
                    self._actions_done.append(tr("onboard.action.plugin_installed", pid=pid))
                    self._log(f"Plugin installed: {pid}")

    def _configure_resource_sharing(self):
        self._actions_done.append(configure_resource_sharing())

    def _configure_filtermate_sharing(self):
        self._actions_done.extend(
            filtermate_sharing_actions(self._log, progress=self._page_summary.set_summary)
        )

    def _log(self, message: str, level=Qgis.MessageLevel.Info):
        _log(message, level)
