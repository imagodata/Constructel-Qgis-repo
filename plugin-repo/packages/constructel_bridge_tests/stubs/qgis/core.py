"""Minimal stand-in for qgis.core, sufficient to import bridge_plugin.py
under plain pytest (no real QGIS runtime). Behavior is NOT faithful to
the real API beyond what's needed for a clean module import — extend as
needed if other constructel_bridge modules require more symbols; a
failing import's traceback names exactly what's missing.
"""
from __future__ import annotations

import hashlib
import re


# Tokens key='v', key="schema"."table" (kept WITH quotes so schema()/table()
# can split them, as in a native QGIS postgres URI) or bare key=v.
_URI_TOKEN_RE = re.compile(r"(\w+)=('([^']*)'|(\"[^\"]*\"(?:\.\"[^\"]*\")?)|(\S+))")
_URI_BARE_RE = re.compile(r"^[\w.\-]+$")


class Qgis:
    QGIS_VERSION_INT = 34400

    class MessageLevel:
        Info = 0
        Warning = 1
        Critical = 2
        Success = 3

    Info = MessageLevel.Info
    Warning = MessageLevel.Warning
    Critical = MessageLevel.Critical
    Success = MessageLevel.Success


class _StubUserProfile:
    def name(self):
        return "default"


class _StubUserProfileManager:
    def userProfile(self):
        return _StubUserProfile()


class _StubAuthManager:
    # Shared across instances like the real Auth Manager (QgsApplication
    # hands out the same manager); tests reset via a fresh module import.
    # Default state is READY (production-normal); tests flip isDisabled for
    # the not-ready path.
    _configs = {}
    _next_id = 1
    # Tests flip this to simulate a refused write (auth DB error, invalid
    # config). Like QGIS, an id already in use is refused too.
    _store_fails = False

    def isDisabled(self):
        return False

    def masterPasswordIsSet(self):
        return True

    def setMasterPassword(self, *_args, **_kwargs):
        return False

    def configIds(self):
        return list(_StubAuthManager._configs)

    def availableAuthMethodConfigs(self, dataprovider=""):
        # Real API: {id: QgsAuthMethodConfig} (name/id only are guaranteed).
        out = {}
        for cid, stored in _StubAuthManager._configs.items():
            cfg = QgsAuthMethodConfig()
            cfg.setId(cid)
            cfg.setName(stored["name"])
            out[cid] = cfg
        return out

    def loadAuthenticationConfig(self, authcfg_id, config, full=False):
        # NOTE: `full` accepted for signature fidelity; the stub stores
        # plaintext and ignores decryption depth. The return is ignored by
        # production and tests alike (unknown ids leave the probe untouched).
        stored = _StubAuthManager._configs.get(authcfg_id)
        if stored is None:
            return None
        config.setId(authcfg_id)
        config.setName(stored["name"])
        # Test-double private write: the real API restores the method on load.
        config._method_name = stored["method"]
        for key, value in stored["config"].items():
            config.setConfig(key, value)
        return None

    def _snapshot(self, config):
        # Test-double introspection: real code never reads these privates.
        return {
            "method": config.method(),
            "name": config.name(),
            "config": dict(config._config),
        }

    def storeAuthenticationConfig(self, config):
        # Real API (QGIS 3.28 -> 4.x, SIP_INOUT): returns (ok, config), never
        # a bare bool -- the tuple is always truthy, callers must read [0].
        # Like QGIS: a refused write leaves an automatic id empty, while a
        # caller-set (fixed) id stays on the config.
        if _StubAuthManager._store_fails or config.id() in _StubAuthManager._configs:
            return False, config
        if not config.id():
            config.setId(f"stub-authcfg-{_StubAuthManager._next_id}")
            _StubAuthManager._next_id += 1
        _StubAuthManager._configs[config.id()] = self._snapshot(config)
        return True, config

    def updateAuthenticationConfig(self, config):
        if config.id() not in _StubAuthManager._configs:
            return False
        _StubAuthManager._configs[config.id()] = self._snapshot(config)
        return True

    def removeAuthenticationConfig(self, authcfg_id):
        _StubAuthManager._configs.pop(authcfg_id, None)
        return True

    # --- Bridge 1.8 revue (D-TLS-1) : CA dans la base d'authentification.
    # Semantique QGIS : id = QgsAuthCertUtils.shaHexForCert, store =
    # remplace, trustedCaCerts() = caches reconstruits (rebuild*).
    _cas = {}
    _trust = {}
    _cache_rebuilds = []
    _ca_store_fails = False

    def certAuthority(self, cert_id):
        from qgis.PyQt.QtNetwork import QSslCertificate

        return _StubAuthManager._cas.get(cert_id) or QSslCertificate()

    def storeCertAuthority(self, cert):
        if _StubAuthManager._ca_store_fails or cert.isNull():
            return False
        _StubAuthManager._cas[QgsAuthCertUtils.shaHexForCert(cert)] = cert
        return True

    def certTrustPolicy(self, cert):
        return _StubAuthManager._trust.get(
            QgsAuthCertUtils.shaHexForCert(cert), QgsAuthCertUtils.CertTrustPolicy.DefaultTrust
        )

    def storeCertTrustPolicy(self, cert, policy):
        if _StubAuthManager._ca_store_fails or cert.isNull():
            return False
        _StubAuthManager._trust[QgsAuthCertUtils.shaHexForCert(cert)] = policy
        return True

    def rebuildCaCertsCache(self):
        _StubAuthManager._cache_rebuilds.append("ca")
        return True

    def rebuildCertTrustCache(self):
        _StubAuthManager._cache_rebuilds.append("trust")
        return True

    def rebuildTrustedCaCertsCache(self):
        _StubAuthManager._cache_rebuilds.append("trusted")
        return True


class QgsAuthCertUtils:
    class CertTrustPolicy:
        DefaultTrust = 0
        Trusted = 1
        Untrusted = 2
        NoPolicy = 3

    @staticmethod
    def shaHexForCert(cert, formatted=False):
        return hashlib.sha1(cert.toPem()).hexdigest()


class QgsApplication:
    _instance = None

    @classmethod
    def instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @staticmethod
    def authManager():
        return _StubAuthManager()

    def userProfileManager(self):
        return _StubUserProfileManager()

    @staticmethod
    def projectStorageRegistry():
        return _PROJECT_STORAGE_REGISTRY

    @staticmethod
    def processingRegistry():
        return _PROCESSING_REGISTRY

    @staticmethod
    def qgisSettingsDirPath():
        return QgsApplication._settings_dir

    _settings_dir = "/tmp/constructel-bridge-stub-profile/"


class QgsProjectStorage:
    """Base de stockage de projet (QGIS >= 3.2) : rien a appeler."""

    def __init__(self):
        pass


class _StubProjectStorageRegistry:
    """Comme QGIS : un stockage par type ; le retrait le detruit."""

    def __init__(self):
        self.backends = {}

    def projectStorageFromType(self, type):
        return self.backends.get(type)

    def registerProjectStorage(self, storage):
        self.backends[storage.type()] = storage

    def unregisterProjectStorage(self, storage):
        self.backends.pop(storage.type(), None)


_PROJECT_STORAGE_REGISTRY = _StubProjectStorageRegistry()


class QgsAuthMethodConfig:
    def __init__(self, method_name=""):
        self._method_name = method_name
        self._config = {}
        self._name = ""
        self._id = ""

    def setId(self, id):
        self._id = id

    def id(self):
        return self._id

    def setName(self, name):
        self._name = name

    def name(self):
        return self._name

    def method(self):
        # Used by wiring tests to assert PKI-Paths vs Basic.
        return self._method_name

    def setConfig(self, key, value):
        self._config[key] = value

    def config(self, key, default=""):
        return self._config.get(key, default)


class QgsCredentials:
    _instance = None

    def __init__(self):
        QgsCredentials._instance = self
        # Test-double : realms pre-caches (revue 29/10, M13).
        self.puts = []

    @classmethod
    def instance(cls):
        # Comme QGIS : toujours une instance (QgsCredentialsNone par defaut).
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def put(self, realm, username, password):
        self.puts.append((realm, username, password))

    def get(self, realm, username, password, message=""):
        return False, username, password

    def request(self, realm, username, password, message=""):
        raise NotImplementedError

    def requestMasterPassword(self, password, stored=False):
        raise NotImplementedError


class QgsDataProvider:
    class ProviderOptions:
        pass


class QgsDataSourceUri:
    """Minimal subset of the real QgsDataSourceUri: parses a postgres
    provider URI string (whitespace-separated key=value / key='value' /
    key="value" tokens) and rebuilds it. Only the connection-parameter
    accessors used by bridge_plugin._fix_layer_credentials are
    implemented; other tokens round-trip verbatim. Anything beyond that
    (table/key/sql clauses, service= connections) is out of scope."""

    class SslMode:
        # Same numeric values as QgsDataSourceUri::SslMode (settings key
        # "sslmode" of a PG connection stores the number as a string).
        SslPrefer = 0
        SslDisable = 1
        SslAllow = 2
        SslRequire = 3
        SslVerifyCa = 4
        SslVerifyFull = 5

    _SSL_NAMES = {0: "prefer", 1: "disable", 2: "allow", 3: "require", 4: "verify-ca", 5: "verify-full"}

    def __init__(self, uri=""):
        self._params = {}
        if uri:
            for match in _URI_TOKEN_RE.finditer(uri):
                key = match.group(1)
                value = match.group(3)
                if value is None:
                    value = match.group(4)
                if value is None:
                    value = match.group(5)
                self._params[key] = value

    def setConnection(self, host, port, database, username, password, sslmode=None, authcfg=None):
        # Bridge 1.8 tests: a faithful-enough setConnection (the real one
        # stores every item; sslmode is an SslMode enum value).
        self._params["host"] = str(host)
        self._params["port"] = str(port)
        self._params["dbname"] = database
        if username:
            self._params["user"] = username
        else:
            self._params.pop("user", None)
        self.setPassword(password)
        if sslmode is not None:
            self.setSslMode(sslmode)
        self.setAuthConfigId(authcfg or "")

    def setDataSource(self, schema, table, geometry_column=None, sql="", key_column=""):
        self._params["table"] = f'"{schema}"."{table}"' if schema else f'"{table}"'
        if geometry_column:
            self._params["geom"] = geometry_column
        else:
            self._params.pop("geom", None)
        if key_column:
            self._params["key"] = key_column

    def setParam(self, key, value):
        self._params[key] = str(value)

    def param(self, key):
        return self._params.get(key, "")

    def setSslMode(self, mode):
        self._params["sslmode"] = self._SSL_NAMES.get(int(mode), str(mode))

    def sslMode(self):
        names = {v: k for k, v in self._SSL_NAMES.items()}
        return names.get(self._params.get("sslmode", "prefer"), 0)

    def schema(self):
        table = self._params.get("table", "")
        if table.startswith('"') and '"."' in table:
            return table.split('"."')[0].strip('"')
        return ""

    def table(self):
        table = self._params.get("table", "")
        if '"."' in table:
            return table.split('"."')[1].strip('"')
        return table.strip('"')

    def geometryColumn(self):
        return self._params.get("geom", "")

    def setSchema(self, schema):
        # Bridge 2.2 (repointage projet -> data) : comme le vrai setSchema,
        # seul le schema de la table change.
        table = self.table()
        self._params["table"] = f'"{schema}"."{table}"' if schema else f'"{table}"'

    def host(self):
        return self._params.get("host", "")

    def username(self):
        return self._params.get("user", "")

    def password(self):
        return self._params.get("password", "")

    def authConfigId(self):
        return self._params.get("authcfg", "")

    def setUsername(self, username):
        self._params["user"] = username

    def setPassword(self, password):
        if password:
            self._params["password"] = password
        else:
            self._params.pop("password", None)

    def setAuthConfigId(self, authcfg_id):
        if authcfg_id:
            self._params["authcfg"] = authcfg_id
        else:
            self._params.pop("authcfg", None)

    def uri(self, *args, **kwargs):
        parts = []
        for key, value in self._params.items():
            if _URI_BARE_RE.match(value):
                parts.append(f"{key}={value}")
            else:
                parts.append(f"{key}='{value}'")
        return " ".join(parts)


class QgsPathResolver:
    """Preprocesseurs de chemins/datasources (QGIS >= 3.22 : id rendu,
    removePathPreprocessor). Test-double : liste ordonnee inspectable."""
    _preprocessors = {}
    _next_id = 1

    @staticmethod
    def setPathPreprocessor(processor):
        pid = f"stub-preprocessor-{QgsPathResolver._next_id}"
        QgsPathResolver._next_id += 1
        QgsPathResolver._preprocessors[pid] = processor
        return pid

    @staticmethod
    def removePathPreprocessor(pid):
        return QgsPathResolver._preprocessors.pop(pid, None) is not None

    @staticmethod
    def apply(path):
        for processor in list(QgsPathResolver._preprocessors.values()):
            path = processor(path)
        return path


class QgsMessageLog:
    # Test-double introspection: real code never reads this; wiring tests
    # assert diagnostics through it. Reset by a fresh module import.
    _messages = []

    @staticmethod
    def logMessage(message, tag="", level=None):
        if level is None:
            level = Qgis.MessageLevel.Info
        QgsMessageLog._messages.append((message, tag, level))


class _StubSignal:
    """Signal enregistreur : connect/disconnect comme PyQt (disconnect d'un
    slot non connecte -> TypeError), emit synchrone pour les tests."""

    def __init__(self):
        self._slots = []

    def connect(self, slot, *_args, **_kwargs):
        self._slots.append(slot)

    def disconnect(self, slot=None):
        if slot is None:
            self._slots = []
        elif slot in self._slots:
            self._slots.remove(slot)
        else:
            raise TypeError("disconnect() failed: not connected")

    def emit(self, *args):
        for slot in list(self._slots):
            slot(*args)


class _StubLayerTreeRoot:
    """Racine de l'arbre de couches du stub : aucun enfant."""

    def children(self):
        return []

    def findLayers(self):
        # Bridge 1.9 tache 9 : l'ecran d'accueil compte les couches de l'arbre.
        return []


class QgsProject:
    _instance = None

    def __init__(self):
        self._layers = {}
        self._next_layer_id = 1
        # Signaux utilises par le plugin (initGui/unload, hooks, perimetre).
        self.layersAdded = _StubSignal()
        self.readProject = _StubSignal()
        self.writeProject = _StubSignal()
        self.layerLoaded = _StubSignal()
        self.cleared = _StubSignal()   # 2.1 : projet QGIS ouvert oublie

    @classmethod
    def instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def mapLayers(self):
        return dict(self._layers)

    def addMapLayer(self, layer, add_to_legend=True):
        # Comme QGIS : la cle est l'id de la couche.
        layer_id = layer.id() if hasattr(layer, "id") else f"stub-layer-{self._next_layer_id}"
        self._next_layer_id += 1
        self._layers[layer_id] = layer
        return layer

    def mapLayer(self, layer_id):
        return self._layers.get(layer_id)

    def layerTreeRoot(self):
        # Arbre de couches vide (Bridge 1.9 tache 6 : _load_selection
        # cherche des groupes 1.8 a ranger) ; les tests d'arbre utilisent le
        # FakeProject de fakes19.
        return _StubLayerTreeRoot()

    def fileName(self):
        return getattr(self, "file_name", "")

    def isDirty(self):
        return getattr(self, "dirty", False)

    def setBadLayerHandler(self, handler):
        self.bad_layer_handler = handler

    # Bridge 1.8 tests (_read_and_clean_project): the XML handed to
    # project.read() is kept for inspection; nothing is parsed.
    def read(self, path):
        with open(path, "r", encoding="utf-8") as f:
            self.read_xml = f.read()
        return True

    def setTitle(self, title):
        self._title = title

    def title(self):
        return getattr(self, "_title", "")

    def setFileName(self, name):
        self.file_name = name

    def setDirty(self, dirty):
        self.dirty = dirty

    def error(self):
        return ""

    # Bridge 1.9 : identite du projet (bridge/operator...). Comme QGIS,
    # readEntry rend (valeur, trouvee) ; les variables projet sont vides.
    def _project_entries(self):
        return self.__dict__.setdefault("_entries", {})

    def readEntry(self, scope, key, default=""):
        entries = self._project_entries()
        if (scope, key) in entries:
            return entries[(scope, key)], True
        return default, False

    def writeEntry(self, scope, key, value):
        self._project_entries()[(scope, key)] = str(value)
        return True

    def customVariables(self):
        return {}


class QgsProjectBadLayerHandler:
    pass


class QgsSettings:
    _store = {}

    def value(self, key, default=None, type=None):
        value = QgsSettings._store.get(key, default)
        if type is bool and isinstance(value, str):
            # Real QGIS persists bools as strings; type=bool converts.
            return value.lower() in ("true", "1")
        return value

    def setValue(self, key, value):
        QgsSettings._store[key] = value

    def remove(self, key):
        QgsSettings._store.pop(key, None)

    def sync(self):
        pass

    # Groupes (revue 2, I-8 : projets recents UI/recentProjects/<n>/path).
    # Seul childGroups() tient compte du groupe courant ; value()/setValue()
    # sont appeles avec des cles absolues par le plugin.
    def beginGroup(self, prefix):
        self.__dict__.setdefault("_groups", []).append(prefix.strip("/"))

    def endGroup(self):
        self.__dict__.setdefault("_groups", []).pop()

    def childGroups(self):
        prefix = "/".join(self.__dict__.get("_groups", []))
        children = set()
        for key in QgsSettings._store:
            if prefix and not key.startswith(prefix + "/"):
                continue
            rest = key[len(prefix) + 1:] if prefix else key
            if "/" in rest:
                children.add(rest.split("/", 1)[0])
        return sorted(children)


class QgsVectorLayer:
    # Constructible like the real one (source, name, provider) so code that
    # creates layers (_ensure_ref_layers) runs under the stub; subclasses in
    # tests override whatever they need.
    def __init__(self, source="", name="", provider=""):
        self._source = source
        self._name = name
        self._provider_type = provider

    def source(self):
        return self._source

    def name(self):
        return self._name

    def id(self):
        # Les doublures de test sous-classent sans appeler __init__.
        return getattr(self, "_layer_id", None) or f"layer-{id(self)}"

    # Proprietes personnalisees (revue 2, I-1/I-2 : marqueur du verrou D2).
    def _custom(self):
        if "_custom_properties" not in self.__dict__:
            self._custom_properties = {}
        return self._custom_properties

    def customProperty(self, key, default=None):
        return self._custom().get(key, default)

    def setCustomProperty(self, key, value):
        self._custom()[key] = value

    def removeCustomProperty(self, key):
        self._custom().pop(key, None)

    def providerType(self):
        return self._provider_type

    def isValid(self):
        return True


class QgsWkbTypes:
    pass


class QgsAttributeEditorContainer:
    pass


class QgsEditorWidgetSetup:
    def __init__(self, *_args, **_kwargs):
        pass


class QgsExpressionContextUtils:
    @staticmethod
    def setProjectVariable(*_args, **_kwargs):
        pass


class QgsExpression:
    @staticmethod
    def isFunctionName(*_args, **_kwargs):
        return False

    @staticmethod
    def registerFunction(*_args, **_kwargs):
        pass

    @staticmethod
    def unregisterFunction(*_args, **_kwargs):
        pass


def qgsfunction(*_args, **_kwargs):
    """Stand-in for the qgis.core qgsfunction decorator factory. Used at
    module level in bridge_expressions.py as
    @qgsfunction(args=..., group=..., usesGeometry=..., referencedColumns=...)
    — must actually be callable at import time, unlike most other stubs
    here (which only need to exist, since they are referenced inside
    function bodies executed later, not during import).
    """
    def _decorator(func):
        return func
    return _decorator


# --- Processing (Bridge 2.3, panneau Ressources) -------------------------------------


class QgsProcessingAlgorithm:
    """Base vide : les scripts du catalogue en heritent."""

    def __init__(self):
        pass

    def name(self):
        return ""

    def displayName(self):
        return self.name()

    def id(self):
        provider = getattr(self, "_provider", None)
        return f"{provider.id()}:{self.name()}" if provider is not None else self.name()

    def createInstance(self):
        return type(self)()


class QgsProcessingModelAlgorithm(QgsProcessingAlgorithm):
    """Doublure : fromFile lit un JSON de test {"name": ..., "children": [ids]}."""

    def __init__(self):
        super().__init__()
        self._name = ""
        self._children = []

    def fromFile(self, path):
        import json as _json
        try:
            with open(path, encoding="utf-8") as handle:
                data = _json.load(handle)
            self._name = data["name"]
            self._children = list(data.get("children", []))
        except Exception:  # noqa: BLE001 -- comme QGIS : False si illisible
            return False
        return True

    def name(self):
        return self._name

    def displayName(self):
        return self._name

    def childAlgorithms(self):
        return {f"c{i}": _StubModelChild(alg_id) for i, alg_id in enumerate(self._children)}


class _StubModelChild:
    def __init__(self, alg_id):
        self._id = alg_id

    def algorithmId(self):
        return self._id


class QgsProcessingProvider:
    def __init__(self):
        self._algs = []

    def id(self):
        return ""

    def icon(self):
        return None

    def addAlgorithm(self, alg):
        if any(a.name() == alg.name() for a in self._algs):
            return False
        alg._provider = self
        self._algs.append(alg)
        return True

    def algorithms(self):
        return list(self._algs)

    def algorithm(self, name):
        return next((a for a in self._algs if a.name() == name), None)

    def loadAlgorithms(self):
        pass

    def refreshAlgorithms(self):
        self._algs = []
        self.loadAlgorithms()


class _StubProcessingRegistry:
    def __init__(self):
        self.providers = {}

    def addProvider(self, provider):
        if provider.id() in self.providers:
            return False
        self.providers[provider.id()] = provider
        provider.loadAlgorithms()
        return True

    def removeProvider(self, provider):
        key = provider if isinstance(provider, str) else provider.id()
        return self.providers.pop(key, None) is not None

    def providerById(self, provider_id):
        return self.providers.get(provider_id)

    def providers_list(self):
        return list(self.providers.values())

    def algorithms(self):
        return [a for p in self.providers.values() for a in p.algorithms()]

    def algorithmById(self, alg_id):
        provider_id, _, name = alg_id.partition(":")
        provider = self.providers.get(provider_id)
        return provider.algorithm(name) if provider is not None else None


_PROCESSING_REGISTRY = _StubProcessingRegistry()
