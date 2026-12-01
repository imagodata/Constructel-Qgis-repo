# Collections de ressources — lots 4, 5a et 5b du Bridge (menu contextuel, gestion, dock par collection) — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** Constructel Bridge 2.4.0 publie un script ou un modèle de l'utilisateur dans une collection depuis le menu contextuel de la boîte à outils Processing et de l'Explorateur (« Ajouter à la collection Bridge… » / « Mettre à jour dans Bridge… », « Nouvelle collection Bridge… », « Gérer les collections Bridge… »), gère les collections (réglages, lecteurs, contributeurs, ressources, quitter, supprimer), et montre dans le dock les ressources regroupées par collection, chargées dans le fournisseur « Constructel » seulement après acceptation de leur version.

**Architecture :** tous les noms SQL de la migration 629 vivent dans **un seul module** (`bridge_collections_sql.py`) ; les appels passent par `bridge_collections_store.py` (patron `bridge_qgis_store` : psycopg2, curseur fermé, lecture par nom de colonne, refus classés par la paire SQLSTATE + HINT). La logique sans Qt est répartie en quatre modules testables sans QGIS : `bridge_resources_publish.py` (source publiable, joints, empreinte, lien fichier → ressource), `bridge_collections_model.py` (visibilité, droits, élargissement, plans d'écriture), `bridge_resources_shared.py` (copie locale des ressources partagées, index hors connexion, confiance par version, identifiants d'algorithme stables) et l'extension de `bridge_resources_model.py` (groupes du dock par collection). Le contrôleur `bridge_collections.py` orchestre dialogues et écritures ; deux modules d'accroche, `bridge_toolbox_hooks.py` (mécanisme Python `ProviderContextMenuActions` de 3.28 à 4.2, mécanisme C++ `QgsProcessingGuiRegistry.registerProviderToolboxContextAction` à partir de 4.4, choisi par capacité) et `bridge_browser_hooks.py` (`QgsDataItemGuiProvider`), appellent ce contrôleur. `bridge_plugin.py` ne fait que câbler (capacités à la connexion, état restauré à la reconnexion, unload).

**Tech Stack :** Python 3.9+ (stdlib : `ast`, `hashlib`, `json`, `os`, `uuid`), PyQGIS 3.28 → 4.99 (Qt5/Qt6), psycopg2 (connexion de session du Bridge), pytest sur les stubs `qgis` et les doublures `fakes_widgets.py`, PyQt5 hors écran pour la fumée Qt réel.

**Spec :** `docs/superpowers/specs/2026-12-01-bridge-ressources-collections-design.md` (décisions 13 à 20, § 4, § 5, § 6.1, § 6.3 à § 6.6, § 7 lots 4, 5a, 5b, § 9), qui amende `docs/superpowers/specs/2026-12-01-bridge-ressources-processing-design.md` (§ 4, § 5, § 8.5 copie locale, § 8.6 confiance par version, décision 12). Contrat base : `farois/docs/superpowers/plans/2026-12-01-collections-processing-lot3b-migration-629.md` (Global Constraints, Tasks 2 à 4, « Contrat livré au Bridge ») et `farois/sql/migrations/628_projet_processing_resources.sql` (plafonds, empreinte, `fn_processing_resource_fetch`).

## Ordre de livraison (trois PR, le menu contextuel d'abord)

| PR | Tâches | Livre | Lots de la spec |
|---|---|---|---|
| A — « Menu contextuel » | 1 à 9 | Boîte à outils et Explorateur : Ajouter / Mettre à jour, Nouvelle collection ; lecture des collections et ressources (couche de données du lot 4) | 5a, partie données du 4 |
| B — « Gérer les collections » | 10 à 12 | Dialogue de gestion, avertissement d'élargissement, entrée « Gérer les collections Bridge… » (boîte à outils, Explorateur) | 5b |
| C — « Dock par collection et confiance » | 13 à 18 | Copie locale des ressources partagées, confiance par version, fournisseur, dock groupé par collection avec menu contextuel et ⚙, badge « visibilité élargie », version 2.4.0 | 4, partie dock de 5a et 5b |

Chaque PR : `python3 -m pytest -q` vert et fumée Qt réel `SMOKE OK` avant merge (Actions désactivé). Merger n'est pas publier : `release.py` sur GO de Simon, **après** la 629 en prod (ordre de la spec § 7).

## Global Constraints

- QGIS **3.28 minimum** (Python 3.9) à **4.99** (Qt5/Qt6) ; enums qualifiés (`Qt.ContextMenuPolicy.CustomContextMenu`, `QMessageBox.StandardButton.Yes`…) ; tout module nouveau commence par `from __future__ import annotations` (garde `test_bridge19_py39.py`).
- Textes **FR / EN / PT** dans `i18n/translations.py`, **un appel `tr` littéral par clé** (K11) : les modules sans Qt rendent des clés (`"coll.vis_projet_all"`, `"coll.err_not_contributor"`…), la vue traduit par une chaîne `if` d'appels littéraux. Préfixes : `coll.*` (collections, dialogues, messages), `res.*` (dock), `menu.coll_*` (entrées de menu contextuel).
- Libellés des entrées de menu contextuel (décision 20), identiques dans la boîte à outils, l'Explorateur et le dock :

  | Clé | FR | EN | PT |
  |---|---|---|---|
  | `menu.coll_add` | Ajouter à la collection Bridge… | Add to Bridge collection… | Adicionar à coleção Bridge… |
  | `menu.coll_update` | Mettre à jour dans Bridge… | Update in Bridge… | Atualizar no Bridge… |
  | `menu.coll_new` | Nouvelle collection Bridge… | New Bridge collection… | Nova coleção Bridge… |
  | `menu.coll_manage` | Gérer les collections Bridge… | Manage Bridge collections… | Gerir coleções Bridge… |

- Les tests comparent aux textes rendus par `tr(...)` (la langue du poste de test est détectée : `en` par défaut), jamais à une chaîne française en dur ; seul `test_bridge24_i18n.py` vérifie la copie exacte dans `TRANSLATIONS`.
- Logique sans Qt ni `qgis` dans `bridge_collections_sql.py`, `bridge_collections_store.py`, `bridge_resources_publish.py`, `bridge_collections_model.py`, `bridge_resources_shared.py`, `bridge_resources_model.py` (garde AST dans `test_bridge24_i18n.py`). Vues Qt testées sur les doublures **et** dans `smoke_real_qt.py` : **chaque nouveau dialogue** (`AddToCollectionDialog` en mode ajout et mise à jour, `NewCollectionDialog`, `CollectionManageDialog` vu du propriétaire, d'un contributeur et d'un lecteur, `TrustDialog`) et le dock groupé par collection.
- Mise en forme par `bridge_home_style.home_style_sheet(palette)` / `set_role` et `bridge_qgis_dialogs.style_dialog` ; **aucune couleur codée en dur** ; dialogues bornés par `fitted_size` et utilisables en **1366×768**.
- **Un script d'autrui n'est jamais importé** avant acceptation de l'empreinte de **sa** version (spec Ressources § 8.6) : ni par le fournisseur, ni par l'Explorateur (analyse `ast` seulement), ni par un dialogue (code affiché en lecture seule depuis la copie vérifiée). De confiance d'office : catalogue, modèles (pas de Python), versions dont `updated_by_user_id = session_user_id` (contrat I1).
- **Base sans fonctions 629** (base 628 seule ou plus ancienne) : toutes les fonctions collections masquées (entrées de menu absentes, groupes du dock absents), **aucune requête `fn_processing_*` exécutée**, aucune boîte, détail au journal seulement.
- **Login partagé** : aucune lecture ni écriture des collections (`_qgis_conn()` rend `None`) ; un clic sur une entrée de menu affiche `coll.nominative_required` dans la barre de messages ; **jamais un 42501 brut** : tout refus passe par `outcome_message` (HINT connu → message traduit ; inconnu → `coll.err_denied`, le texte serveur va au journal).
- Le paramètre de délégation `p_as_user` n'est **jamais** passé.
- Lectures en base dans le fil de l'interface par `plugin._db_read` (reconnexion et relecture une fois, PR #54) ; écritures par `plugin._qgis_conn()`. Contenus récupérés (`fn_processing_resource_fetch`) seulement pour les versions qui ont changé.
- Copie locale des ressources partagées : `<profil>/constructel_bridge/resources/shared/<id>/<sha256[:16]>/` (décision 12), fichier principal `script.py` ou `model.model3` (noms de l'empreinte de la base), joints à côté ; index `…/shared/index.json` de la dernière lecture réussie ; liens fichier → ressource dans `…/resources/links.json`.
- Plafonds repris de la 628 côté Bridge : fichier principal 1 à 1 048 576 octets, UTF-8, modèle commençant par `<` après BOM et blancs ; 20 joints au plus, 1 048 576 octets chacun, chemin ≤ 200 caractères conforme à `^([a-z0-9_-]+(\.[a-z0-9_-]+)*/){0,3}[a-z0-9_-]+(\.[a-z0-9_-]+)*\.(svg|qml|png|txt|md|json|csv)$` (casse ignorée), aucun nom réservé `(^|/)(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|/|$)`, unicité casse ignorée, aucun nom à la fois fichier et dossier, aucun dossier `script.py/` ni `model.model3/` ; nom de collection et de ressource 1 à 100 caractères sans caractère de contrôle, sans blanc en tête ni en queue ; description ≤ 2000 ; 20 logins par appel de membres.
- Version **2.4.0** (Task 18). Pas de `release.py`.
- Vérifications : `python3 -m pytest -q` à la racine du worktree (**1958 passed, 1 skipped** sur `origin/main` 711e1e4) et `QT_QPA_PLATFORM=offscreen python3 plugin-repo/packages/constructel_bridge_tests/smoke_real_qt.py` → `SMOKE OK`. Pas de Docker.
- Commits terminés par `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Contrat base et accroches QGIS (faits vérifiés le 01/12)

- **629** (plan Farois, Task 4 et « Contrat livré au Bridge ») : lecture `fn_processing_collections_visible()`, `fn_processing_collection_items()`, `fn_processing_resources_visible()` (colonne `collection_ids uuid[]`, `updated_by_user_id`, `session_user_id`), `fn_processing_resource_fetch(id)` ; écriture `fn_processing_resource_save(p_id, p_name, p_kind, p_content, p_description, p_file_paths, p_file_contents, p_expected_version, p_collection_id)`, `fn_processing_resource_delete`, `fn_processing_collection_create / update / set_share_project / set_qgis_project / delete / members_set / members_remove / members_list / leave / item_add / item_remove / item_acknowledge`. La 629 est en cours d'implémentation : **si un nom, un paramètre ou une colonne diffère à l'arrivée, seul `bridge_collections_sql.py` change** (les lectures se font par nom de colonne, Task 2).
- **Boîte à outils, QGIS 3.28 → 4.2** : `processing.gui.ProviderActions.ProviderContextMenuActions.registerProviderContextMenuActions(actions: list)` / `deregisterProviderContextMenuActions(actions)` ; actions dérivées de `processing.gui.ContextAction.ContextAction` (`__init__` pose `name = None`, `is_separator = False` ; `setData(alg, toolbox)` pose `itemData`) ; le menu appelle pour chaque action `setData(alg, toolbox)`, puis `isEnabled()`, puis crée `QAction(action.name)` relié à `execute()`.
- **Boîte à outils, QGIS ≥ 4.4** : `QgsGui.processingGuiRegistry().registerProviderToolboxContextAction(provider_id: str, action: QgsProcessingToolboxContextAction)` (propriété transférée au registre). Le menu parcourt **toutes** les actions enregistrées, quelle que soit la clé, appelle `isCompatibleWithAlgorithm(provider_id, algorithm_name)` puis affiche `actionName()` (fixé au constructeur `QgsProcessingToolboxContextAction(name)`) et appelle `trigger(context)` (`context.algorithmName()`, `context.providerId()`, `context.parentWidget()`). **`deregisterProviderToolboxContextActions(provider_id)` supprime toutes les actions de la clé** : le Bridge enregistre sous sa propre clé `"constructel_bridge"` et ne désenregistre que celle-là. En 4.4, l'ancienne classe Python `ProviderContextMenuActions` existe encore (dépréciée, elle transfère vers le registre C++ sous la clé `"deprecated"`) : la détection prend **le mécanisme C++ s'il existe, sinon le mécanisme Python, jamais les deux**.
- Fournisseurs des outils de l'utilisateur : `"script"` (fichier par `processing.script.ScriptUtils.findAlgorithmSource(name)`, présent de 3.28 à 4.x), `"model"` (`QgsProcessingModelAlgorithm.sourceFilePath()`), `"project"` (modèles du projet, sans fichier : sérialisés par `toFile`).
- **Explorateur** : `QgsGui.dataItemGuiProviderRegistry().addProvider(p)` / `removeProvider(p)` ; `QgsDataItemGuiProvider.populateContextMenu(item, menu, selectedItems, context)`. Les fichiers `.py` (`QgsPyDataItem`, QGIS) et `.model3` (`ProcessingModelItem`, plugin Processing) sont des éléments dont `path()` est le chemin du fichier.

## Review Focus

1. **Désinstaller nos actions supprime celles de QGIS** (« Modifier le script… », « Ajouter aux favoris ») : sous 4.4, désenregistrer la clé `"script"` ou `""` détruit les actions natives ; sous 3.28, vider la liste Python retire celles des autres plugins. Attendu : après `uninstall`, les actions étrangères restent. Test : `test_desinstaller_ne_touche_pas_aux_actions_de_qgis` (Task 8), sur les deux mécanismes.
2. **Extension rechargée ou reconnexion** (Plugin Reloader, `_install_collections` rejoué) : entrées dupliquées dans le menu. Attendu : quatre entrées, jamais huit. Test : `test_installer_deux_fois_quatre_actions` (Task 8) et `test_explorateur_installe_une_fois` (Task 9).
3. **Version modifiée entre la liste et la récupération** du contenu : la confiance porterait sur une empreinte qui n'est pas celle de la copie chargée. Attendu : l'index retient l'empreinte des fichiers **récupérés**, et une version d'autrui inconnue redevient « à approuver ». Test : `test_version_changee_entre_liste_et_fetch` (Task 13).
4. **Fichier `.py` piège dans l'Explorateur** (50 Mo, binaire, non UTF-8, script qui écrit un fichier à l'import) : figer QGIS ou exécuter du code au clic droit. Attendu : taille lue par `stat` avant toute lecture, analyse `ast` seulement, aucune entrée. Test : `test_source_depuis_fichier_jamais_importe_ni_lu_si_trop_gros` (Task 3).
5. **Instantané périmé** : la ressource a été publiée depuis un autre poste, le menu propose « Ajouter » ; la base répond `PRES_NAME_EXISTS`. Attendu : proposition « Mettre à jour la ressource existante » avec l'identifiant et la version du DETAIL, jamais un doublon ni un message brut. Test : `test_nom_existant_propose_la_mise_a_jour` (Task 6).

---

## Fichiers

| Fichier | Rôle | Tâches |
|---|---|---|
| `constructel_bridge/bridge_collections_sql.py` (créé) | **tous** les noms SQL 629, requêtes, colonnes attendues, HINT → statut, détection | 1 |
| `constructel_bridge/bridge_collections_store.py` (créé) | appels psycopg2, lignes typées, classement des refus | 2 |
| `constructel_bridge/bridge_resources_publish.py` (créé) | source publiable (sans import), joints, empreinte, liens fichier → ressource, éligibilité | 3 |
| `constructel_bridge/bridge_collections_model.py` (créé) | collections proposées, visibilité, choix ajout / mise à jour, droits, plans de membres, élargissement | 4, 10 |
| `constructel_bridge/bridge_collections_dialogs.py` (créé) | `AddToCollectionDialog`, `NewCollectionDialog`, `PublishConflictDialog` | 5 |
| `constructel_bridge/bridge_people_picker.py` | libellés de rôle paramétrables | 5 |
| `constructel_bridge/bridge_collections.py` (créé) | `CollectionsController` : instantané, flux publier / créer / gérer, messages | 6, 12 |
| `constructel_bridge/bridge_plugin.py` | capacités, contrôleur, accroches, reconnexion, projet QGIS ouvert, unload | 7, 9, 16 |
| `constructel_bridge/bridge_toolbox_hooks.py` (créé) | actions de la boîte à outils, deux mécanismes | 8, 12 |
| `constructel_bridge/bridge_browser_hooks.py` (créé) | fournisseur d'interface de l'Explorateur | 9, 12 |
| `constructel_bridge/bridge_collections_manage.py` (créé) | `CollectionManageDialog` | 11 |
| `constructel_bridge/bridge_resources_shared.py` (créé) | copie locale partagée, index, purge, confiance, identifiants stables, plan | 13 |
| `constructel_bridge/bridge_resources_provider.py` | chargement des ressources partagées | 14 |
| `constructel_bridge/bridge_resources_model.py`, `bridge_resources_dock.py` | groupes par collection, en-têtes ⚙, menus, badge ; `TrustDialog` | 15, 17 |
| `constructel_bridge/bridge_resources.py` | lecture partagée, rendu, actions du dock, confiance | 16, 17 |
| `constructel_bridge/i18n/translations.py`, `metadata.txt` | textes, version 2.4.0 | toutes, 18 |
| `constructel_bridge_tests/fakes24.py` (créé) | `FakeConn`, `FakeCursor`, `PgError`, fabriques de lignes 629 | 2 |
| `constructel_bridge_tests/stubs/qgis/core.py`, `stubs/qgis/gui.py` | `createInstance`, `setName`, `sourceFilePath`, `toFile` ; `QgsGui`, `QgsDataItemGuiProvider` | 8, 9, 14 |
| `constructel_bridge_tests/fakes_widgets.py` | `_FileDialog`, `_MessageBox` (réponses programmées) | 5 |
| `constructel_bridge_tests/smoke_real_qt.py` | `smoke_collections_dialogs`, `smoke_collection_manage`, `smoke_trust`, dock par collection | 5, 11, 15, 17 |
| `constructel_bridge_tests/test_bridge24_*.py` (créés) | un fichier par tâche, nommé dans la tâche | toutes |

Chemins relatifs à `plugin-repo/packages/`.

---

## PR A — « Menu contextuel » (lot 5a et couche de données du lot 4)

### Task 1 : noms SQL et détection de la 629

**Files :** Create `constructel_bridge/bridge_collections_sql.py`, `constructel_bridge_tests/test_bridge24_collections_sql.py`

**Interfaces :**
- Produces :
  - `FN: dict[str, str]` — clés logiques → nom de fonction du schéma `projet` : `collections_visible`, `collection_items`, `resources_visible`, `resource_fetch`, `resource_save`, `resource_delete`, `collection_create`, `collection_update`, `collection_set_share_project`, `collection_set_qgis_project`, `collection_delete`, `members_set`, `members_remove`, `members_list`, `collection_leave`, `item_add`, `item_remove`, `item_acknowledge` (valeurs = noms du contrat 629 ci-dessus).
  - `REQUIRED_READ = ("collections_visible", "collection_items", "resources_visible", "resource_fetch")`, `REQUIRED_PUBLISH = REQUIRED_READ + ("resource_save", "collection_create")`, `REQUIRED_MANAGE` = toutes les clés.
  - `@dataclass(frozen=True) CollectionCaps(read: bool = False, publish: bool = False, manage: bool = False)` ; `NO_COLLECTION_CAPS = CollectionCaps()`.
  - `DETECT_QUERY: str` — commence par `SELECT /* bridge:collections_caps */` (marqueur visé par les doublures, distinct de `bridge_projets.CAPABILITIES_QUERY`) ; moitié « fonctions » de `bridge_projets.CAPABILITIES_QUERY` (`pg_proc` du schéma `projet`, `proname = ANY(%s)`, `bool_or(has_schema_privilege(USAGE) AND has_function_privilege(EXECUTE))`, `GROUP BY proname`), lignes `("f", proname, allowed)` ; paramètre `list(FN.values())`.
  - `parse_caps(rows) -> CollectionCaps` — un drapeau n'est vrai que si toutes les fonctions requises sont présentes **et** exécutables.
  - Requêtes, une constante par appel, qualifiées `projet.` et typées (`%s::uuid`, `%s::text[]`, `%s::bytea[]`…) : `COLLECTIONS_QUERY`, `ITEMS_QUERY`, `RESOURCES_QUERY` (`SELECT * FROM projet.<fn>()`), `FETCH_QUERY`, `SAVE_QUERY` (9 paramètres, ordre du contrat), `DELETE_RESOURCE_QUERY`, `CREATE_QUERY` (4), `UPDATE_QUERY` (4), `SET_SHARE_PROJECT_QUERY`, `SET_QGIS_PROJECT_QUERY`, `DELETE_COLLECTION_QUERY`, `MEMBERS_SET_QUERY` (id, logins, rôle), `MEMBERS_REMOVE_QUERY`, `MEMBERS_LIST_QUERY`, `LEAVE_QUERY`, `ITEM_ADD_QUERY`, `ITEM_REMOVE_QUERY`, `ITEM_ACK_QUERY`.
  - Colonnes attendues (lecture par nom, Task 2) : `COLLECTION_COLUMNS`, `ITEM_COLUMNS`, `RESOURCE_COLUMNS`, `MEMBER_COLUMNS` (noms des `RETURNS TABLE` du contrat).
  - `ROLE_READER = "reader"`, `ROLE_CONTRIBUTOR = "contributor"`, `MAX_LOGINS_PER_CALL = 20`.
  - `HINT_STATUS: dict[str, str]` — HINT → statut (constantes de statut définies ici et réexportées par le store) : `PRES_VERSION_CONFLICT`→`conflict` ; `PRES_NAME_EXISTS`→`name_taken` ; `PRES_COLL_NOT_FOUND`, `PRES_NOT_FOUND`→`gone` ; `PRES_COLL_NOT_OWNER`, `PRES_NOT_OWNER`, `QGISP_NOT_OWNER`, `QGISP_ADMIN_ONLY`→`denied` ; `PRES_NOT_CONTRIBUTOR`→`not_contributor` ; `PRES_PROJET_FORBIDDEN`, `QGISP_PROJET_FORBIDDEN`→`projet_denied` ; `PRES_QGIS_FORBIDDEN`→`qgis_denied` ; `PRES_NOT_ELIGIBLE`→`ineligible` ; `PRES_BAD_NAME`, `PRES_BAD_ARGS`, `PRES_NOT_ATTACHED`, `PRES_BAD_KIND`, `PRES_BAD_CONTENT`, `PRES_BAD_PATH`, `PRES_KIND_FIXED`→`invalid` ; `PRES_TOO_LARGE`, `PRES_TOO_MANY_FILES`→`too_large` ; `QGISP_NOT_NOMINATIVE`→`nominative`.
  - Constantes de HINT lues ailleurs (aucun autre module n'écrit `PRES_`) : `HINT_NAME_EXISTS`, `HINT_BAD_PATH`, `HINT_BAD_CONTENT`, `HINT_BAD_NAME`, `HINT_KIND_FIXED`, `HINT_NOT_ATTACHED`.

- [ ] **Step 1 : écrire les tests**

```python
def test_noms_sql_concentres_dans_un_seul_module():
    for path in PLUGIN_DIR.glob("*.py"):
        if path.name != "bridge_collections_sql.py":
            text = path.read_text(encoding="utf-8")
            assert "fn_processing_" not in text and "PRES_" not in text, path.name

def test_base_629_toutes_capacites():
    caps = sql.parse_caps([("f", name, True) for name in sql.FN.values()])
    assert (caps.read, caps.publish, caps.manage) == (True, True, True)

def test_base_628_seule_rien():
    rows = [("f", "fn_processing_resources_visible", True), ("f", "fn_processing_resource_save", True),
            ("f", "fn_processing_resource_fetch", True), ("f", "fn_processing_resource_delete", True)]
    assert sql.parse_caps(rows) == sql.NO_COLLECTION_CAPS

def test_fonction_sans_execute_ne_compte_pas():
    rows = [("f", name, name != sql.FN["collection_create"]) for name in sql.FN.values()]
    caps = sql.parse_caps(rows)
    assert caps.read and not caps.publish and not caps.manage

def test_requetes_qualifiees_sans_delegation():
    queries = [v for k, v in vars(sql).items() if k.endswith("_QUERY")]
    assert len(queries) == 19
    for q in queries:
        assert q.startswith("SELECT") and "p_as_user" not in q
    assert sql.SAVE_QUERY.count("%s") == 9 and "%s::uuid)" in sql.SAVE_QUERY   # p_collection_id en dernier

def test_hints_du_contrat_629():
    assert {"PRES_NOT_CONTRIBUTOR", "PRES_COLL_NOT_FOUND", "PRES_COLL_NOT_OWNER", "PRES_NOT_ELIGIBLE",
            "PRES_NAME_EXISTS", "PRES_VERSION_CONFLICT", "QGISP_NOT_NOMINATIVE"} <= set(sql.HINT_STATUS)
```

Plus la garde « module sans Qt » (AST : aucun import `qgis`, `PyQt`).

- [ ] **Step 2 :** `python3 -m pytest -q plugin-repo/packages/constructel_bridge_tests/test_bridge24_collections_sql.py` → FAIL (`ModuleNotFoundError`).
- [ ] **Step 3 : implémenter** le module (constantes seulement, plus `parse_caps` calqué sur `bridge_projets.parse_capabilities`).
- [ ] **Step 4 :** même commande → PASS ; `python3 -m pytest -q` → vert.
- [ ] **Step 5 : commit** `feat(bridge): noms SQL des collections (migration 629) concentrés dans un module, détection par capacité`.

---

### Task 2 : appels en base des collections

**Files :** Create `constructel_bridge/bridge_collections_store.py`, `constructel_bridge_tests/fakes24.py`, `constructel_bridge_tests/test_bridge24_collections_store.py`

**Interfaces :**
- Consumes : Task 1 ; `bridge_db_session.is_connection_lost`.
- Produces :
  - Lignes (`@dataclass(frozen=True)`, horodatages en chaîne ISO, uuid en `str`) : `CollectionRow(id, name, description, owner, owner_display, projet_id, projet_code, projet_label, share_project: bool, attached_qgis_project, version: int, my_role, can_add: bool, reader_count: Optional[int], contributor_count: Optional[int], item_count: int, updated_at)` ; `ItemRow(collection_id, resource_id, resource_owner, resource_owner_display, added_at, operant: bool, is_mine: bool, widened: Optional[bool])` ; `SharedResourceRow(id, name, kind, description, owner, owner_display, version: int, sha256, updated_at, updated_by_display, is_owner: bool, file_count: int, total_bytes: int, updated_by_user_id, session_user_id, collection_ids: tuple)` ; `MemberRow(username, display_name, unit, role, operant: bool)` ; `CollectionsSnapshot(collections: tuple, items: tuple, resources: tuple)` ; `FetchResult(version: int, sha256: str, files: tuple)` (`files` = `((path, bytes), …)`, fichier principal en tête).
  - `SaveRequest(resource_id: Optional[str], name, kind, content: bytes, description: Optional[str], files: tuple, expected_version: Optional[int], collection_id: Optional[str])`.
  - `CollOutcome(status: str, value=None, hint: str = "", message: str = "", detail: str = "", count: Optional[int] = None)` ; statuts réexportés de Task 1 plus `ok`, `missing`, `error`.
  - `classify(exc) -> CollOutcome` — patron `bridge_qgis_store.classify_error` ; HINT inconnu : `FP409`→`conflict`, `22023`→`invalid`, `42501`→`denied`, sinon `error` ; `name_taken` : `value = (id, version)` lus dans le DETAIL `id <uuid>, version <n>` ; `ineligible` : `count` = dernier entier du message.
  - Lectures (erreur → valeur neutre et journal ; **connexion perdue → relevée** pour `plugin._db_read`) : `read_caps(conn, log=None) -> CollectionCaps`, `read_snapshot(conn, log=None) -> Optional[CollectionsSnapshot]`, `fetch_resource(conn, resource_id, log=None) -> Optional[FetchResult]` (0 ligne → `None`), `members_list(conn, collection_id, log=None) -> Optional[list]`.
  - Écritures (ne lèvent jamais ; rendent `CollOutcome`) : `save_resource(conn, request, log=None)` (`value = (id, version, sha256)`), `delete_resource(conn, resource_id)`, `create_collection(conn, name, description, projet_id, share_project)` (`value = (id, version)`), `update_collection(conn, collection_id, name, description, expected_version)` (`value` = nouvelle version), `set_share_project(conn, collection_id, flag)`, `set_qgis_project(conn, collection_id, name_or_none)`, `delete_collection`, `members_set(conn, collection_id, logins, role)`, `members_remove(conn, collection_id, logins)`, `leave(conn, collection_id)`, `item_add`, `item_remove`, `item_acknowledge(conn, collection_id, resource_id)` ; `apply_steps(conn, steps: Sequence[tuple[Callable, tuple]]) -> CollOutcome` — exécute dans l'ordre, s'arrête au premier refus (`value` = nombre d'étapes réussies, statut et HINT du refus).
  - Lecture par nom de colonne : `_rows(conn, sql, params) -> list[dict]` à partir de `cursor.description` ; une colonne attendue absente → lecture en échec (journal « colonne <x> absente ») et valeur neutre ; contenus `memoryview` convertis en `bytes`.
- `fakes24.py` : `PgError(Exception)` (attributs `pgcode`, `diag.message_hint`, `diag.message_primary`, `diag.message_detail`) ; `LostError` (classe nommée `OperationalError`, sans `pgcode`) ; `FakeCursor` / `FakeConn(script: dict[str, object])` — la réponse est choisie par la première clé contenue dans le SQL : liste de dicts (lignes, `description` tirée des clés), exception (levée), ou appelable ; `conn.calls` journalise `(sql, params)` ; fabriques de lignes brutes (dicts) `collection(**kw)`, `item(**kw)`, `resource(**kw)` aux valeurs par défaut du contrat, et d'objets typés `collection_row`, `item_row`, `resource_row`, `member`, `snapshot(collections=(), items=(), resources=())`, `projet(code)` (`ProjetInfo` d'identifiant `p-<code>`), utilisées par toutes les tâches suivantes.

- [ ] **Step 1 : écrire les tests** (`FakeConn` de `fakes24`)

```python
def test_snapshot_lu_par_nom_de_colonne_dans_n_importe_quel_ordre():
    row = dict(reversed(list(f24.collection(id="c1", name="Outils GoFiber", reader_count=None).items())))
    conn = f24.FakeConn({sql.FN["collections_visible"]: [row], sql.FN["collection_items"]: [],
                         sql.FN["resources_visible"]: [f24.resource(id="r1", collection_ids=["c1"])]})
    snap = store.read_snapshot(conn)
    assert snap.collections[0].name == "Outils GoFiber" and snap.collections[0].reader_count is None
    assert snap.resources[0].collection_ids == ("c1",)

def test_colonne_absente_lecture_neutre():
    row = f24.collection(); row.pop("can_add")
    conn = f24.FakeConn({sql.FN["collections_visible"]: [row]})
    assert store.read_snapshot(conn) is None

def test_connexion_perdue_relevee_erreur_sql_neutre():
    with pytest.raises(f24.LostError):
        store.read_snapshot(f24.FakeConn({sql.FN["collections_visible"]: f24.LostError()}))
    assert store.read_snapshot(f24.FakeConn({sql.FN["collections_visible"]: f24.PgError("42883")})) is None

def test_fetch_principal_en_tete_et_octets():
    conn = f24.FakeConn({sql.FN["resource_fetch"]: [
        {"version": 3, "sha256": "a" * 64, "path": "script.py", "content": memoryview(b"x = 1\n")},
        {"version": 3, "sha256": "a" * 64, "path": "style/b1.qml", "content": b"<qml/>"}]})
    assert store.fetch_resource(conn, "r1") == store.FetchResult(3, "a" * 64,
        (("script.py", b"x = 1\n"), ("style/b1.qml", b"<qml/>")))

def test_save_parametres_dans_l_ordre_du_contrat():
    conn = f24.FakeConn({sql.FN["resource_save"]: [{"saved_id": "r1", "saved_version": 1, "saved_sha256": "b" * 64}]})
    out = store.save_resource(conn, store.SaveRequest(None, "Export B1", "script", b"x", None,
                                                      (("a.svg", b"<svg/>"),), None, "c1"))
    assert out.status == "ok" and out.value == ("r1", 1, "b" * 64)
    params = conn.calls[-1][1]
    assert (params[0], params[1], params[2], params[5], params[7], params[8]) == (None, "Export B1", "script", ["a.svg"], None, "c1")

@pytest.mark.parametrize("code,hint,status", [
    ("42501", "PRES_NOT_CONTRIBUTOR", "not_contributor"), ("42501", "PRES_COLL_NOT_FOUND", "gone"),
    ("42501", "QGISP_NOT_NOMINATIVE", "nominative"), ("23514", "PRES_NOT_ELIGIBLE", "ineligible"),
    ("42501", "INCONNU", "denied"), ("FP409", "", "conflict"), ("54000", "PRES_TOO_LARGE", "too_large")])
def test_classement_des_refus(code, hint, status):
    assert store.classify(f24.PgError(code, hint=hint, message="permission denied for function x")).status == status

def test_nom_existant_detail_id_version():
    out = store.classify(f24.PgError("FP409", hint="PRES_NAME_EXISTS", detail="id 06290000-0000-4000-8000-000000000603, version 3"))
    assert out.value == ("06290000-0000-4000-8000-000000000603", 3)

def test_apply_steps_s_arrete_au_premier_refus():
    conn = f24.FakeConn({sql.FN["collection_set_share_project"]: [{"r": True}],
                         sql.FN["members_set"]: f24.PgError("23514", hint="PRES_NOT_ELIGIBLE", message="refus : 2 personne(s)")})
    out = store.apply_steps(conn, [(store.set_share_project, ("c1", True)), (store.members_set, ("c1", ["a"], "reader")),
                                   (store.members_remove, ("c1", ["b"]))])
    assert (out.status, out.value, out.count) == ("ineligible", 1, 2)
    assert not any(sql.FN["members_remove"] in q for q, _ in conn.calls)
```

- [ ] **Step 2 :** `python3 -m pytest -q plugin-repo/packages/constructel_bridge_tests/test_bridge24_collections_store.py` → FAIL.
- [ ] **Step 3 : implémenter** le store (contenus en `psycopg2.Binary` par le helper `_binary` de `bridge_qgis_store`, réutilisé par import ; tableaux `bytea[]` en liste de `Binary`).
- [ ] **Step 4 :** → PASS ; suite complète verte.
- [ ] **Step 5 : commit** `feat(bridge): lecture et écriture des collections Processing (migration 629), refus classés par HINT`.

---

### Task 3 : source publiable, joints, empreinte, liens

**Files :** Create `constructel_bridge/bridge_resources_publish.py`, `constructel_bridge_tests/test_bridge24_publish.py`

**Interfaces :**
- Consumes : `bridge_resources_catalog.tree_content_sha256` (même algorithme d'empreinte que la base, 628 § digest).
- Produces :
  - `MAX_FILE_BYTES = 1048576`, `MAX_ATTACHMENTS = 20`, `MAX_PATH_CHARS = 200`, `ATTACHMENT_RE`, `RESERVED_RE` (expressions des Global Constraints, `re.IGNORECASE`), `ELIGIBLE_PROVIDERS = ("script", "model", "project")`.
  - `@dataclass(frozen=True) PublishSource(kind: str, display_name: str, path: Optional[str], content: Optional[bytes], provider_id: str = "", algorithm_name: str = "")` — `path` ou `content` (modèle du projet).
  - `script_defines_algorithm(text: str) -> bool` — `ast.parse` : une classe dont une base se termine par `QgsProcessingAlgorithm` (nom ou attribut), ou une fonction décorée par `alg` / `alg(...)` (nom ou attribut `.alg`) ; `SyntaxError`/`ValueError` → `False`.
  - `source_from_file(path: str) -> Optional[PublishSource]` — extension `.py` / `.model3` (casse ignorée), fichier régulier, `os.stat` ≤ `MAX_FILE_BYTES` **avant** lecture, UTF-8, `.py` qui `script_defines_algorithm`, `.model3` qui passe `main_file_problem` ; `display_name` = nom du fichier sans extension. Ne lève jamais.
  - `main_file_problem(kind: str, content: bytes) -> str` — `""` ou `"empty"`, `"too_large"`, `"not_utf8"`, `"not_model"`.
  - `attachment_paths(main_path: Optional[str], files: Sequence[str]) -> list[tuple[str, str]]` — `(chemin relatif POSIX, chemin absolu)` : relatif au dossier du fichier principal s'il y est (un script qui lit `os.path.dirname(__file__)` continue de marcher), sinon nom de base.
  - `attachments_problem(pairs: Sequence[tuple[str, str]], sizes: Sequence[int]) -> tuple[str, str]` — `("", "")` ou `(clé, chemin)`, clés `"too_many"`, `"bad_path"`, `"too_large"`, `"duplicate"`, `"file_dir_clash"`.
  - `resource_digest(files: Mapping[str, bytes]) -> str` — empreinte de la base (chemin UTF-8 `\0` taille `\0` contenu, chemins triés par point de code).
  - `default_name(source: PublishSource) -> str` — caractères de contrôle retirés, `strip()`, 100 caractères au plus.
  - `is_excluded_path(path: str, profile_dir: str) -> bool` — sous `<profil>/constructel_bridge/resources/` ou `<profil>/resource_sharing/` (comparaison `normcase(abspath)`).
  - `algorithm_eligible(provider_id: str, algorithm_name: str, catalogue_names: frozenset, source_path: Optional[str], profile_dir: str) -> bool` — fournisseur dans `ELIGIBLE_PROVIDERS`, nom absent du catalogue Constructel (doublon Resource Sharing, spec Ressources § 8.8), chemin non exclu.
  - `@dataclass(frozen=True) Link(resource_id: str, attachments: tuple)` ; `class LinkStore(path: Path)` : `get(file_path) -> Optional[Link]`, `record(file_path, resource_id, attachments)`, `forget(resource_id)`, `path_of(resource_id) -> Optional[str]` ; clé `normcase(abspath)` ; JSON `{"format": 1, "links": {…}}` écrit dans `.tmp` puis `os.replace` ; fichier illisible → magasin vide.
  - `find_published(source: PublishSource, mine: Sequence[SharedResourceRow], links: LinkStore) -> Optional[SharedResourceRow]` — lien vers une ressource encore dans `mine` (`is_owner`), sinon même `default_name` et même `kind` parmi `mine`.

- [ ] **Step 1 : écrire les tests**

```python
def test_empreinte_identique_a_la_base():          # vecteur R2 des recettes 628 / 629
    assert pub.resource_digest({"script.py": b"x = 1\n"}) == "fccd4c87fbd1124cebce6204f06d08b132b3ce507be0aecc76ffc1ced96db7ba"

@pytest.mark.parametrize("text,expected", [
    ("from qgis.core import QgsProcessingAlgorithm\nclass A(QgsProcessingAlgorithm): pass", True),
    ("import qgis.core as c\nclass A(c.QgsProcessingAlgorithm): pass", True),
    ("from qgis.processing import alg\n@alg(name='a', label='A', group='g', group_label='G')\ndef f(i, p, c, f): pass", True),
    ("print('x')", False), ("class A(:", False)])
def test_script_definit_un_algorithme(text, expected):
    assert pub.script_defines_algorithm(text) is expected

def test_source_depuis_fichier_jamais_importe_ni_lu_si_trop_gros(tmp_path):
    sentinel = tmp_path / "importe"
    script = tmp_path / "Export_B1.PY"
    script.write_text(f"open({str(sentinel)!r}, 'w').close()\nfrom qgis.core import QgsProcessingAlgorithm\n"
                      "class A(QgsProcessingAlgorithm): pass\n", encoding="utf-8")
    src = pub.source_from_file(str(script))
    assert src.kind == "script" and src.display_name == "Export_B1" and not sentinel.exists()
    big = tmp_path / "gros.py"; big.write_bytes(b"#" * (pub.MAX_FILE_BYTES + 1))
    assert pub.source_from_file(str(big)) is None
    (tmp_path / "bin.py").write_bytes(b"\xff\xfe\x00")
    assert pub.source_from_file(str(tmp_path / "bin.py")) is None
    (tmp_path / "m.model3").write_bytes(b"\xef\xbb\xbf \n<!DOCTYPE model>")
    assert pub.source_from_file(str(tmp_path / "m.model3")).kind == "model"

def test_chemins_des_joints(tmp_path):
    main = tmp_path / "scripts" / "export.py"
    pairs = pub.attachment_paths(str(main), [str(tmp_path / "scripts" / "style" / "b1.qml"), str(tmp_path / "doc" / "LISEZMOI.md")])
    assert [p for p, _ in pairs] == ["style/b1.qml", "LISEZMOI.md"]

@pytest.mark.parametrize("paths,sizes,key", [
    ([f"f{i}.svg" for i in range(21)], [1] * 21, "too_many"), (["../x.svg"], [1], "bad_path"), (["a.exe"], [1], "bad_path"),
    (["con.txt"], [1], "bad_path"), (["a/b/c/d/e.svg"], [1], "bad_path"), (["A.svg", "a.svg"], [1, 1], "duplicate"),
    (["style.svg", "style.svg/a.svg"], [1, 1], "file_dir_clash"), (["script.py/a.svg"], [1], "file_dir_clash"),
    (["b1.qml"], [pub.MAX_FILE_BYTES + 1], "too_large"), (["style/b1.qml"], [10], "")])
def test_joints_regles_de_la_base(paths, sizes, key):
    assert pub.attachments_problem([(p, "/abs/" + p) for p in paths], sizes)[0] == key

def test_liens_et_ressource_deja_publiee(tmp_path):
    links = pub.LinkStore(tmp_path / "links.json")
    links.record(str(tmp_path / "Export_B1.py"), "r1", ("style/b1.qml",))
    assert pub.LinkStore(tmp_path / "links.json").get(str(tmp_path / "Export_B1.py")) == pub.Link("r1", ("style/b1.qml",))
    src = pub.PublishSource("script", "Export_B1", str(tmp_path / "Export_B1.py"), None)
    mine = [f24.resource_row(id="r2", name="Export_B1", kind="script", is_owner=True)]
    assert pub.find_published(src, mine, links).id == "r2"            # lien perdu -> même nom, même type
    assert pub.find_published(src, [f24.resource_row(id="r3", name="Export_B1", is_owner=False)], links) is None
    (tmp_path / "links.json").write_text("{", encoding="utf-8")
    assert pub.LinkStore(tmp_path / "links.json").get(str(tmp_path / "Export_B1.py")) is None

@pytest.mark.parametrize("provider,name,path,ok", [
    ("script", "export_b1", "/w/scripts/x.py", True), ("project", "m", None, True), ("model", "m", "/w/m.model3", True),
    ("native", "buffer", None, False), ("constructel", "export_b1", None, False),
    ("script", "layers_to_atlas", "/w/x.py", False), ("script", "x", "{profile}/resource_sharing/c/x.py", False)])
def test_eligibilite(provider, name, path, ok, tmp_path):
    path = path.format(profile=tmp_path) if path else None
    assert pub.algorithm_eligible(provider, name, frozenset({"layers_to_atlas"}), path, str(tmp_path)) is ok
```


- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter.** **Step 4 :** → PASS, suite verte.
- [ ] **Step 5 : commit** `feat(bridge): source publiable sans import, joints aux règles de la base, liens fichier vers ressource`.

---

### Task 4 : modèle des collections (proposer, visibilité, ajout ou mise à jour)

**Files :** Create `constructel_bridge/bridge_collections_model.py`, `constructel_bridge_tests/test_bridge24_collections_model.py`, `constructel_bridge_tests/test_bridge24_i18n.py`

**Interfaces :**
- Consumes : Tasks 2, 3 ; `bridge_projets.sort_key`.
- Produces :
  - `addable(collections: Sequence[CollectionRow]) -> list` — `can_add` seulement, triées par `sort_key(name)` puis `id`.
  - `visibility_parts(c: CollectionRow) -> tuple[tuple[str, dict], ...]` — dans cet ordre : `("coll.vis_projet_all", {"code"})` si `projet_id` et `share_project`, sinon `("coll.vis_projet_restricted", {"code"})` si `projet_id` ; `("coll.vis_qgis", {"name"})` si rattachée ; si les effectifs sont connus (propriétaire) : `("coll.vis_readers", {"count"})` et `("coll.vis_contributors", {"count"})` quand > 0 ; s'ils sont `None` (contributeur, lecteur) : `("coll.vis_members_unknown", {})` ; rien de tout cela → `(("coll.vis_private", {}),)`.
  - `publish_choice(source: PublishSource, snapshot: Optional[CollectionsSnapshot], links: LinkStore) -> tuple[str, Optional[SharedResourceRow]]` — `("update", row)` si `find_published` sur les ressources `is_owner` de l'instantané, sinon `("add", None)` ; sans instantané : `("add", None)`.
  - `collection_names(snapshot, resource_id) -> list[str]` — noms des collections visibles contenant la ressource, triés.
- `test_bridge24_i18n.py` (créé ici, étendu par chaque tâche) : `KEYS_24` (liste des clés du lot), trois langues non vides et mêmes variables `{x}` ; aucun `tr(` à argument non littéral dans `MODULES_24` (modules Qt du lot, liste étendue au fil des tâches) ; aucun import `qgis` / `PyQt` dans `PURE_MODULES_24`.

- [ ] **Step 1 : écrire les tests**

```python
def test_visibilite_projet_restreint_et_effectifs():
    c = f24.collection_row(projet_id="p1", projet_code="GOFIBER", share_project=False, reader_count=1, contributor_count=2)
    assert cm.visibility_parts(c) == (("coll.vis_projet_restricted", {"code": "GOFIBER"}),
                                      ("coll.vis_readers", {"count": 1}), ("coll.vis_contributors", {"count": 2}))

def test_visibilite_ayants_droit_projet_qgis_et_membres_inconnus():
    c = f24.collection_row(projet_id="p1", projet_code="GOFIBER", share_project=True, attached_qgis_project="Tracé Ixelles",
                           my_role="contributor", reader_count=None, contributor_count=None)
    assert cm.visibility_parts(c) == (("coll.vis_projet_all", {"code": "GOFIBER"}), ("coll.vis_qgis", {"name": "Tracé Ixelles"}),
                                      ("coll.vis_members_unknown", {}))

def test_collection_privee():
    assert cm.visibility_parts(f24.collection_row(reader_count=0, contributor_count=0)) == (("coll.vis_private", {}),)

def test_collections_proposees_triees_sans_accents():
    rows = [f24.collection_row(id="2", name="Écoles", can_add=True), f24.collection_row(id="1", name="dépôt", can_add=True),
            f24.collection_row(id="3", name="Lu seulement", can_add=False)]
    assert [c.id for c in cm.addable(rows)] == ["1", "2"]

def test_choix_ajout_ou_mise_a_jour(tmp_path):
    links = pub.LinkStore(tmp_path / "l.json")
    src = pub.PublishSource("script", "Export_B1", str(tmp_path / "e.py"), None)
    assert cm.publish_choice(src, None, links) == ("add", None)
    snap = f24.snapshot(resources=[f24.resource_row(id="r1", name="Export_B1", is_owner=True)])
    assert cm.publish_choice(src, snap, links)[0] == "update"
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter** ; clés `coll.vis_*` dans `translations.py` (FR : « projet métier {code}, personnes choisies », « ayants droit {code} », « projet QGIS {name} », « {count} lecteur(s) », « {count} contributeur(s) », « personnes choisies par le propriétaire », « moi seul »). **Step 4 :** → PASS.
- [ ] **Step 5 : commit** `feat(bridge): modèle des collections (collections proposées, visibilité lisible, ajout ou mise à jour)`.

---

### Task 5 : dialogues « Ajouter à la collection » et « Nouvelle collection »

**Files :** Create `constructel_bridge/bridge_collections_dialogs.py`, `constructel_bridge_tests/test_bridge24_collections_dialogs.py` ; Modify `constructel_bridge/bridge_people_picker.py`, `constructel_bridge_tests/fakes_widgets.py`, `constructel_bridge_tests/smoke_real_qt.py`, `i18n/translations.py`, `test_bridge24_i18n.py`

**Interfaces :**
- Consumes : Task 4 ; `bridge_qgis_dialogs.style_dialog`, `fitted_size`, `CHOICE_*` ; `bridge_people_picker.PeoplePicker`.
- Produces :
  - `PeoplePicker(search, parent=None, excluded=(), right_labels: Optional[tuple] = None)` — `right_labels` = (libellé du droit faux, libellé du droit vrai) déjà traduits ; défaut inchangé (`people.right_open`, `people.right_edit`) ; `chosen()` inchangé (`(login, bool)`).
  - `@dataclass(frozen=True) PublishForm(collection_id: Optional[str], name: str, description: str, attachments: tuple)` (chemins absolus).
  - `AddToCollectionDialog(title_name: str, mode: str, collections: Sequence[CollectionRow], present_in: Sequence[str], initial: PublishForm, pick_files: Callable[[], list], new_collection: Callable[[], Optional[CollectionRow]], parent=None)` — `mode` `"add"` : collection obligatoire (bouton « Ajouter » inactif sans collection ni nom) ; `"update"` : ligne « Présente dans : … », combo « Ajouter aussi à » avec l'entrée « (aucune) », bouton « Mettre à jour ». Ligne « Visible de : … » recalculée à chaque changement de collection (parts de `visibility_parts`, joints par « · »). « + Nouvelle collection… » appelle `new_collection()` et sélectionne la collection rendue. Méthodes : `form() -> PublishForm`, `show_problem(text: str)` (libellé `muted`, dialogue laissé ouvert), `preselect(collection_id)`.
  - `@dataclass(frozen=True) NewCollectionRequest(name, description, projet_id: Optional[str], share_project: bool, qgis_project: Optional[str], readers: tuple, contributors: tuple)`.
  - `NewCollectionDialog(projets: Sequence[ProjetInfo], qgis_projects: Sequence[str], search: Callable, parent=None)` — nom, description, « Projet métier » (combo, « (aucun) » d'abord, aide « fixé à la création »), case « Partager avec tous les ayants droit » active seulement avec un projet métier, « Projet QGIS » (combo des projets QGIS modifiables, « (aucun) »), personnes (`PeoplePicker` à libellés `coll.role_reader` / `coll.role_contributor`, recherche refaite au changement de projet métier : `search(projet_code, prefix, exclude)`), ligne « Visible de : … » ; `request() -> NewCollectionRequest`.
  - `PublishConflictDialog(name: str, creating: bool, detail: str, parent=None)` — sous-classe de `bridge_qgis_dialogs.ConflictDialog` ; création (`PRES_NAME_EXISTS`) : boutons « Mettre à jour la ressource existante » (`CHOICE_OVERWRITE`), « Choisir un autre nom » (`CHOICE_RENAME`), « Annuler » ; mise à jour (`PRES_VERSION_CONFLICT`) : « Écraser », « Enregistrer sous un autre nom », « Annuler ».
  - `fakes_widgets` : `_FileDialog` (`getOpenFileNames` rend la réponse programmée), `_MessageBox` (`question` rend la réponse programmée, journalise titre et texte).

Esquisse exacte (spec § 6.4), FR : titre « Ajouter « {name} » à une collection » / « Mettre à jour « {name} » » ; libellés « Collection : », « + Nouvelle collection… », « Nom de la ressource : », « Description : », « Fichiers joints : », « + Joindre », « Visible de : {parts} », « Présente dans : {names} », « Ajouter aussi à : », « Annuler », « Ajouter », « Mettre à jour ». Taille voulue (620, 460), bornée par `fitted_size`.

- [ ] **Step 1 : écrire les tests** (doublures, fixture calquée sur `test_bridge23_resources_dock.dock`)

```python
def test_ajout_exige_une_collection(dlg):
    d = dlg.AddToCollectionDialog("Export B1", "add", [], (), dlg.PublishForm(None, "Export B1", "", ()), lambda: [], lambda: None)
    assert not d.ok_button.isEnabled()

def test_ajout_formulaire_et_visible_de(dlg):
    cols = [f24.collection_row(id="c1", name="Outils GoFiber", projet_id="p", projet_code="GOFIBER", share_project=True,
                               reader_count=0, contributor_count=2)]
    d = dlg.AddToCollectionDialog("Export B1", "add", cols, (), dlg.PublishForm(None, "Export B1", "", ()), lambda: ["/w/b1.qml"], lambda: None)
    d.attach_button.click()
    assert d.visible_label.text() == tr("coll.visible_from", parts=" · ".join([tr("coll.vis_projet_all", code="GOFIBER"),
                                                                          tr("coll.vis_contributors", count=2)]))
    assert d.form() == dlg.PublishForm("c1", "Export B1", "", ("/w/b1.qml",))

def test_nouvelle_collection_depuis_le_dialogue_selectionnee(dlg):
    created = f24.collection_row(id="c9", name="Mes brouillons", can_add=True)
    d = dlg.AddToCollectionDialog("Export B1", "add", [], (), dlg.PublishForm(None, "Export B1", "", ()), lambda: [], lambda: created)
    d.new_button.click()
    assert d.form().collection_id == "c9" and d.ok_button.isEnabled()

def test_mise_a_jour_collection_facultative(dlg):
    d = dlg.AddToCollectionDialog("Export B1", "update", [f24.collection_row(id="c1", can_add=True)], ("Outils GoFiber",),
                                  dlg.PublishForm(None, "Export B1", "d", ()), lambda: [], lambda: None)
    assert d.form().collection_id is None and d.ok_button.isEnabled() and "Outils GoFiber" in d.present_label.text()

def test_partager_ayants_droit_seulement_avec_projet_metier(dlg):
    d = dlg.NewCollectionDialog((f24.projet("GOFIBER"),), ("Tracé Ixelles",), lambda *a: [])
    assert not d.share_check.isEnabled()
    d.projet_combo.setCurrentIndex(1)
    assert d.share_check.isEnabled()
    d.name_edit.setText("Outils GoFiber"); d.share_check.setChecked(True)
    assert d.request().projet_id == "p-GOFIBER" and d.request().share_project is True

def test_roles_lecteur_contributeur(dlg):
    d = dlg.NewCollectionDialog((), (), lambda *a: [])
    d.picker.choose(EligibleUser("jlemaire", "J. Lemaire", "SIG")); d.picker.set_right("jlemaire", True)
    assert d.request().contributors == ("jlemaire",) and d.request().readers == ()
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter** ; ajouter à `smoke_real_qt.py` une fonction `smoke_collections_dialogs()` (les deux modes d'`AddToCollectionDialog`, `NewCollectionDialog` avec projet métier coché, `PublishConflictDialog` dans les deux cas : construire, `show()`, `processEvents()`, `reject()`), appelée depuis `main()` et ajoutée au relevé final.
- [ ] **Step 4 :** pytest → PASS ; `QT_QPA_PLATFORM=offscreen python3 plugin-repo/packages/constructel_bridge_tests/smoke_real_qt.py` → `SMOKE OK`.
- [ ] **Step 5 : commit** `feat(bridge): dialogues Ajouter à la collection et Nouvelle collection`.

---

### Task 6 : contrôleur des collections (publier, créer)

**Files :** Create `constructel_bridge/bridge_collections.py`, `constructel_bridge_tests/test_bridge24_collections_controller.py` ; Modify `i18n/translations.py`, `test_bridge24_i18n.py`

**Interfaces :**
- Consumes : Tasks 2 à 5.
- Produces :
  - `@dataclass(frozen=True) SessionView(connected: bool, nominative: bool, caps: CollectionCaps, projets: tuple, qgis_projects_editable: tuple, catalogue_names: frozenset)`.
  - `class CollectionsController(conn: Callable[[], object], db_read: Callable, session: Callable[[], SessionView], profile_dir: str, parent: Callable[[], object], bar: Callable[[], object], log: Callable[[str], None], dialogs: Optional[Dialogs] = None, store=bridge_collections_store, ask: Optional[Callable[[str, str], bool]] = None)` :
    - `snapshot: Optional[CollectionsSnapshot]` ; `links: LinkStore` (`<profil>/constructel_bridge/resources/links.json`) ; `add_listener(callback)` (appelé après chaque relecture réussie).
    - `refresh() -> Optional[CollectionsSnapshot]` — seulement si `connected`, `nominative` et `caps.read` ; `db_read(lambda c: store.read_snapshot(c, log))`.
    - `available() -> bool` — `connected and caps.publish` (vrai en login partagé : l'entrée apparaît et explique).
    - `eligible(provider_id, algorithm_name, path) -> bool` — `available()` et `algorithm_eligible(…, session().catalogue_names, …)`.
    - `choice(source) -> str` — `publish_choice(...)[0]`, sur l'instantané en mémoire (aucune requête : appelé à chaque ouverture du menu).
    - `publish(source: PublishSource, preselect: Optional[str] = None) -> bool` ; `new_collection(source: Optional[PublishSource] = None) -> Optional[CollectionRow]` ; `manage(collection_id: Optional[str] = None)` (Task 12).
  - `Dialogs` : fabriques injectables (`add`, `new`, `conflict`, `pick_files`) ; défaut = classes de Task 5.
  - `outcome_message(outcome: CollOutcome) -> str` — chaîne `if` littérale par statut (et, pour `invalid`, par HINT comparé aux constantes `sql.HINT_BAD_PATH`, `HINT_BAD_CONTENT`, `HINT_KIND_FIXED`, `HINT_NOT_ATTACHED`, `HINT_BAD_NAME`) ; `denied` et `error` : message générique traduit, **jamais** `outcome.message`.
- Flux `publish` (spec § 6.3, § 6.4) :
  1. Garde : non connecté → `coll.offline` ; `not nominative` → `coll.nominative_required` ; `not caps.publish` → journal, rien d'autre. Aucun dialogue, aucune requête dans ces trois cas.
  2. `refresh()` puis choix ajout / mise à jour ; dialogue prérempli (`default_name`, description de la ressource en mise à jour, joints du lien).
  3. Validation locale (`main_file_problem`, `attachment_paths` + `attachments_problem`) → `show_problem`, dialogue maintenu.
  4. `store.save_resource(conn(), SaveRequest(...))` — création : `resource_id=None`, `expected_version=None`, `collection_id` choisi ; mise à jour : identifiant et version de l'instantané, `collection_id` = « Ajouter aussi à » ou `None`.
  5. `name_taken` (création) → `PublishConflictDialog(creating=True)` : « Mettre à jour la ressource existante » rejoue en mise à jour avec `(id, version)` du DETAIL ; « autre nom » rouvre le dialogue. `conflict` (mise à jour) → « Écraser » relit l'instantané et rejoue avec la version courante ; « autre nom » → création sous un nouveau nom. Annuler → rien.
  6. Succès : `links.record(path, id, chemins relatifs des joints)` si `source.path` ; `refresh()` ; listeners ; barre de messages `coll.published` (`{name}`, `{collection}`) ou `coll.updated`.
- Flux `new_collection` : `NewCollectionDialog` ; `create_collection` puis, par `apply_steps`, `members_set` contributeurs, `members_set` lecteurs (paquets de 20), `set_qgis_project` ; un refus après la création → message `coll.created_partially` (`{step}`) + `outcome_message`, collection gardée ; `refresh()` ; si `source` : `publish(source, preselect=<id créé>)`. Rend la collection créée (lue dans l'instantané).

- [ ] **Step 1 : écrire les tests** (store factice : objet à méthodes programmées, `conn` = `object()`)

```python
def test_login_partage_aucun_dialogue_ni_requete(ctl):
    ctl.session_view = replace(ctl.session_view, nominative=False)
    assert ctl.publish(SRC) is False
    assert ctl.bar.infos == [tr("coll.nominative_required")] and ctl.store.calls == [] and ctl.dialogs.opened == []

def test_ajout_enregistre_lien_et_relit(ctl, tmp_path):
    ctl.dialogs.next_form = PublishForm("c1", "Export B1", "", (str(tmp_path / "style" / "b1.qml"),))
    ctl.store.answers["save_resource"] = [CollOutcome("ok", value=("r1", 1, "s" * 64))]
    assert ctl.publish(SRC) is True
    req = ctl.store.calls_of("save_resource")[0]
    assert (req.collection_id, req.resource_id, [p for p, _ in req.files]) == ("c1", None, ["style/b1.qml"])
    assert ctl.links.get(SRC.path).resource_id == "r1" and ctl.store.count("read_snapshot") >= 2

def test_nom_existant_propose_la_mise_a_jour(ctl):
    ctl.store.answers["save_resource"] = [CollOutcome("name_taken", value=("r7", 3), hint=sql.HINT_NAME_EXISTS),
                                          CollOutcome("ok", value=("r7", 4, "s" * 64))]
    ctl.dialogs.conflict_choice = CHOICE_OVERWRITE
    assert ctl.publish(SRC) is True
    retry = ctl.store.calls_of("save_resource")[1]
    assert (retry.resource_id, retry.expected_version, retry.collection_id) == ("r7", 3, "c1")

def test_conflit_de_version_ecraser_relit_la_version(ctl): ...   # 2e appel avec la version relue (5), pas 3

def test_refus_traduit_jamais_brut(ctl):
    ctl.store.answers["save_resource"] = [CollOutcome("denied", hint="X", message="permission denied for function fn_x")]
    ctl.publish(SRC)
    assert ctl.dialogs.problems[-1] == tr("coll.err_denied") and "permission denied" not in " ".join(ctl.dialogs.problems)

def test_joint_refuse_avant_tout_appel(ctl):
    ctl.dialogs.next_form = PublishForm("c1", "Export B1", "", ("/w/../x.exe",))
    ctl.publish(SRC)
    assert ctl.store.calls_of("save_resource") == [] and ctl.dialogs.problems

def test_nouvelle_collection_puis_ajout_preselectionne(ctl):
    ctl.dialogs.next_new = NewCollectionRequest("Mes brouillons", "", None, False, None, (), ("jlemaire",))
    ctl.store.answers["create_collection"] = [CollOutcome("ok", value=("c9", 1))]
    ctl.new_collection(SRC)
    assert ctl.store.calls_of("members_set")[0][1:] == (["jlemaire"], "contributor")
    assert ctl.dialogs.preselected == "c9"

def test_creation_partielle_signalee(ctl): ...                    # members_set refusé : message coll.created_partially, refresh

def test_modele_du_projet_publie_par_contenu(ctl):
    ctl.publish(PublishSource("model", "Contrôle", None, b"<model/>", "project", "controle"))
    assert ctl.store.calls_of("save_resource")[0].content == b"<model/>" and ctl.links.path_of("r1") is None
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter** ; clés `coll.offline`, `coll.nominative_required`, `coll.published`, `coll.updated`, `coll.created_partially`, `coll.err_*` (une par statut et par HINT ci-dessus). **Step 4 :** → PASS.
- [ ] **Step 5 : commit** `feat(bridge): contrôleur des collections — publier, mettre à jour, créer une collection, conflits et refus traduits`.

---

### Task 7 : câblage dans le plugin (capacités, reconnexion, unload)

**Files :** Modify `constructel_bridge/bridge_plugin.py` ; Create `constructel_bridge_tests/test_bridge24_collections_wiring.py`

**Interfaces :**
- Consumes : Tasks 2, 6 ; `_load_projet_registry`, `_reset_projet_registry`, `_SESSION_STATE`, `_db_read`, `_qgis_conn`, `_list_qgis_projects`, `_eligible_users`, `_notify_resources_connected`.
- Produces :
  - `self._collection_caps` (`NO_COLLECTION_CAPS` par défaut) : lu dans `_load_projet_registry` par `collections_store.read_caps(self._conn, log=self._log)` (dans le même `try` que les capacités projet : connexion perdue → registre illisible, comme aujourd'hui) ; remis à `NO_COLLECTION_CAPS` par `_reset_projet_registry` ; ajouté à `_SESSION_STATE` (reconnexion dégradée : restauré).
  - `self._collections: Optional[CollectionsController]` créé par `_install_collections()` à la fin d'`initGui` (après `_install_resources`) ; erreur → journal, le Bridge démarre sans.
  - `_collections_session() -> SessionView` — `connected`, `_is_nominative_session()`, `_collection_caps`, `self._projets`, noms des projets QGIS `is_owner or can_edit` de `_list_qgis_projects()` (liste vide si `None`), `catalogue_names` = noms d'algorithme du catalogue (`name` des identifiants `constructel:<name>` chargés par le fournisseur, via `self._resources.catalogue_algorithm_names()` ajouté à `ResourcesController`).
  - `_notify_resources_connected` : après l'identité du catalogue, `self._collections.refresh()` (aucune requête si login partagé ou sans capacité).
  - `unload` : accroches retirées (Tasks 8, 9) **avant** le contrôleur ; `_unload_collections()`.

- [ ] **Step 1 : écrire les tests** (`bp18`, connexion factice `fakes24.FakeConn` posée sur le plugin)

```python
def test_capacites_lues_au_chargement_du_registre(plugin):
    plugin._conn = f24.FakeConn({"bridge:collections_caps": [("f", n, True) for n in sql.FN.values()], **REGISTRY_EMPTY})
    plugin._load_projet_registry()
    assert plugin._collection_caps.publish

def test_reinitialisees_a_la_deconnexion_et_restaurees_si_reconnexion_degradee(plugin): ...

def test_login_partage_aucune_requete_collections(plugin):
    plugin._auth_mode = AUTH_MODE_SHARED
    plugin._conn = f24.FakeConn({"bridge:collections_caps": [("f", n, True) for n in sql.FN.values()], **REGISTRY_EMPTY})
    plugin._load_projet_registry()
    assert not any("fn_processing_" in q for q, _ in plugin._conn.calls)

def test_base_628_aucune_requete_collections(plugin): ...           # détection sans fonctions 629
```

(`REGISTRY_EMPTY` : réponses vides aux requêtes du registre, clé `pg_class` de `CAPABILITIES_QUERY` et `projet_couches` de `PROJETS_QUERY`.)

```python

def test_installation_en_echec_journalisee_sans_bloquer(plugin, monkeypatch): ...

def test_unload_retire_accroches_puis_controleur(plugin): ...        # ordre vérifié par un journal factice
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter.** **Step 4 :** → PASS ; suite verte (`test_bridge23_reconnect.py` compris).
- [ ] **Step 5 : commit** `feat(bridge): collections câblées dans le plugin (capacités à la connexion, état restauré à la reconnexion)`.

---

### Task 8 : menu contextuel de la boîte à outils (deux mécanismes)

**Files :** Create `constructel_bridge/bridge_toolbox_hooks.py`, `constructel_bridge_tests/test_bridge24_toolbox_hooks.py` ; Modify `stubs/qgis/gui.py`, `stubs/qgis/core.py`, `bridge_plugin.py`, `i18n/translations.py`, `test_bridge24_i18n.py`

**Interfaces :**
- Consumes : Tasks 3, 6, 7.
- Produces :
  - `ACTION_KEY = "constructel_bridge"`.
  - `@dataclass(frozen=True) ToolboxHandlers(eligible: Callable[[str, str, Optional[str]], bool], choice: Callable[[PublishSource], str], add: Callable[[PublishSource], object], update: Callable[[PublishSource], object], new: Callable[[Optional[PublishSource]], object], manage: Optional[Callable[[], object]] = None, log: Callable[[str], None] = lambda m: None)`.
  - `mechanism() -> Optional[str]` — `"cpp"` si `qgis.gui.QgsGui.processingGuiRegistry()` a `registerProviderToolboxContextAction` **et** `qgis.gui` a `QgsProcessingToolboxContextAction` ; sinon `"python"` si `processing.gui.ProviderActions.ProviderContextMenuActions` et `processing.gui.ContextAction.ContextAction` s'importent ; sinon `None`.
  - `source_for(provider_id: str, algorithm_name: str, algorithm=None, tmp_dir: Optional[str] = None) -> Optional[PublishSource]` — `"script"` : `ScriptUtils.findAlgorithmSource(name)` puis `source_from_file` ; `"model"` : `algorithm.sourceFilePath()` puis `source_from_file` ; `"project"` (ou modèle sans fichier) : `algorithm.toFile(<tmp_dir>/<name>.model3)`, lu en octets → `PublishSource(kind="model", path=None, content=…)` ; algorithme retrouvé par `QgsApplication.processingRegistry().algorithmById(f"{provider_id}:{algorithm_name}")` s'il n'est pas fourni. Toute erreur → `None` + journal.
  - `light_source(provider_id, algorithm_name, algorithm) -> Optional[PublishSource]` — **sans lire de fichier** (appelée à chaque ouverture du menu) : `kind` par le fournisseur, `path` par `findAlgorithmSource` / `sourceFilePath()` (vide → `None`), `display_name = algorithm.displayName()` ; sert à `eligible` et `choice`. `source_for` (lecture, validation, sérialisation) n'est appelée qu'au déclenchement et garde ce même `display_name`.
  - `class ToolboxHooks` : `install(handlers) -> bool` (désinstalle d'abord ce qui l'a déjà été : idempotent) ; `uninstall()` ; `actions` (liste des objets enregistrés).
  - Quatre actions, dans cet ordre : ajout (`menu.coll_add`, visible si éligible et `choice == "add"`), mise à jour (`menu.coll_update`, éligible et `choice == "update"`), nouvelle collection (`menu.coll_new`, éligible), gérer (`menu.coll_manage`, éligible et `handlers.manage` non `None` — branché en Task 12). Exception dans `eligible`/`choice` → action invisible et journal ; exception dans un déclenchement → journal + `coll.err_unexpected` dans la barre.
  - Mécanisme `"cpp"` : sous-classes de `QgsProcessingToolboxContextAction` construites par une fabrique (la classe n'existe pas sous 3.28), `super().__init__(tr(...))`, `isCompatibleWithAlgorithm(provider_id, algorithm_name)`, `trigger(context)` (nom et fournisseur lus dans `context`) ; enregistrement `registerProviderToolboxContextAction(ACTION_KEY, action)` ; désinstallation `deregisterProviderToolboxContextActions(ACTION_KEY)` puis oubli des références (objets détruits par le registre).
  - Mécanisme `"python"` : sous-classes de `ContextAction` (`super().__init__()` puis `self.name = tr(...)`), `isEnabled()` lit `self.itemData` (algorithme : `provider().id()`, `name()`), `execute()` ; enregistrement `registerProviderContextMenuActions(list)` ; désinstallation `deregisterProviderContextMenuActions(nos objets)` (`ValueError` ignorée).
  - `bridge_plugin` : `self._toolbox_hooks = ToolboxHooks()` installé par `_install_collections` avec les gestionnaires du contrôleur ; retiré par `_unload_collections`.
- Stubs : `qgis.gui.QgsGui` (`processingGuiRegistry()` → registre factice **sans** méthodes de contexte par défaut, forme 3.28 ; `dataItemGuiProviderRegistry()` → Task 9) ; les tests montent le mécanisme voulu (`monkeypatch` de `qgis.gui` et de `sys.modules["processing…"]`). `qgis.core` : `QgsProcessingModelAlgorithm.sourceFilePath()`, `toFile(path)`, `setName(name)` ; `QgsProcessingAlgorithm.provider()`, `createInstance()`.

- [ ] **Step 1 : écrire les tests** (fixtures `toolbox_py` et `toolbox_cpp`, chacune avec une action étrangère `EDIT = "Edit Script…"` déjà enregistrée, compatible avec le seul fournisseur `script`, clé `"script"` en C++)

```python
@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_quatre_actions_libelles_et_compatibilite(fixture, request, handlers):
    tb = request.getfixturevalue(fixture)
    hooks = th.ToolboxHooks(); assert hooks.install(handlers(manage=lambda: None))
    shown = tb.menu_for("script", "export_b1")             # rejoue le protocole du menu QGIS du mécanisme
    assert shown == [EDIT, tr("menu.coll_add"), tr("menu.coll_new"), tr("menu.coll_manage")]
    assert tb.menu_for("native", "buffer") == []                # « Modifier le script… » factice : fournisseur script seul

def test_mise_a_jour_a_la_place_de_l_ajout(toolbox_cpp, handlers):
    th.ToolboxHooks().install(handlers(choice=lambda src: "update"))
    assert tr("menu.coll_update") in toolbox_cpp.menu_for("script", "export_b1")
    assert tr("menu.coll_add") not in toolbox_cpp.menu_for("script", "export_b1")

@pytest.mark.parametrize("fixture", ["toolbox_py", "toolbox_cpp"])
def test_desinstaller_ne_touche_pas_aux_actions_de_qgis(fixture, request, handlers):
    tb = request.getfixturevalue(fixture)
    hooks = th.ToolboxHooks(); hooks.install(handlers()); hooks.uninstall()
    assert tb.menu_for("script", "export_b1") == [EDIT]
    if fixture == "toolbox_cpp":
        assert tb.registry.deregistered == [th.ACTION_KEY]

def test_installer_deux_fois_quatre_actions(toolbox_cpp, handlers):
    hooks = th.ToolboxHooks(); hooks.install(handlers()); hooks.install(handlers())
    assert len(toolbox_cpp.registry.actions_of(th.ACTION_KEY)) == 4

def test_44_avec_ancienne_classe_python_encore_importable(toolbox_cpp, toolbox_py, handlers):
    assert th.mechanism() == "cpp"
    th.ToolboxHooks().install(handlers())
    assert toolbox_py.python_actions_ours() == []

def test_indisponible_aucune_entree(toolbox_py, handlers):
    th.ToolboxHooks().install(handlers(eligible=lambda *a: False))
    assert toolbox_py.menu_for("script", "export_b1") == [EDIT]

def test_exception_dans_l_eligibilite_n_ouvre_pas_le_menu_casse(toolbox_cpp, handlers):
    th.ToolboxHooks().install(handlers(eligible=lambda *a: 1 / 0))
    assert toolbox_cpp.menu_for("script", "export_b1") == [EDIT]

def test_declenchement_script_modele_et_modele_du_projet(toolbox_cpp, handlers, tmp_path): ...
    # script : chemin de findAlgorithmSource ; modèle : sourceFilePath ; projet : contenu écrit par toFile dans tmp_dir

def test_aucun_mecanisme_journalise(monkeypatch, handlers): ...       # mechanism() None : install rend False, journal
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter** ; clés `menu.coll_*` (Global Constraints), `coll.err_unexpected`. **Step 4 :** → PASS ; fumée Qt réel inchangée → `SMOKE OK`.
- [ ] **Step 5 : commit** `feat(bridge): menu contextuel de la boîte à outils — Ajouter à la collection, Mettre à jour, Nouvelle collection (QGIS 3.28 à 4.2 et 4.4+)`.

---

### Task 9 : menu contextuel de l'Explorateur

**Files :** Create `constructel_bridge/bridge_browser_hooks.py`, `constructel_bridge_tests/test_bridge24_browser_hooks.py` ; Modify `stubs/qgis/gui.py`, `bridge_plugin.py`

**Interfaces :**
- Consumes : Tasks 3, 6, 8 (`ToolboxHandlers` réutilisé tel quel).
- Produces :
  - `make_provider(handlers: ToolboxHandlers, profile_dir: str)` — instance d'une sous-classe de `QgsDataItemGuiProvider` (fabrique) : `name()` → `"constructel_bridge_collections"` ; `populateContextMenu(item, menu, selectedItems, context)` : rien si plus d'un élément sélectionné ; `path = item.path()` ; `source_from_file(path)` non `None`, `not is_excluded_path(path, profile_dir)`, `handlers.eligible("script" | "model", display_name, path)` → séparateur puis les mêmes entrées que la boîte à outils (ajout **ou** mise à jour, nouvelle collection, gérer si branché), chacune `menu.addAction(texte)` reliée à son gestionnaire. Toute exception → journal, menu laissé tel quel.
  - `class BrowserHooks` : `install(handlers, profile_dir) -> bool` (idempotent), `uninstall()` — `QgsGui.dataItemGuiProviderRegistry().addProvider` / `removeProvider` ; référence forte gardée.
  - `bridge_plugin` : installé et retiré avec les accroches de la boîte à outils.
- Stubs : `qgis.gui.QgsDataItemGuiProvider` (base vide), registre factice (`addProvider`, `removeProvider`, `providers`).

- [ ] **Step 1 : écrire les tests**

```python
def test_py_avec_algorithme_trois_entrees(browser, handlers, tmp_path):
    path = write_script(tmp_path / "export.py")
    menu = browser.populate(path)
    assert menu.texts() == ["", tr("menu.coll_add"), tr("menu.coll_new")]

def test_py_sans_algorithme_ni_modele_rien(browser, tmp_path): ...       # print('x') ; .txt ; dossier
def test_copie_locale_du_bridge_exclue(browser, tmp_path): ...           # <profil>/constructel_bridge/resources/shared/…/script.py
def test_selection_multiple_rien(browser, tmp_path): ...
def test_indisponible_rien(browser, handlers, tmp_path): ...
def test_declencher_appelle_publish_avec_la_source(browser, handlers, tmp_path): ...
def test_explorateur_installe_une_fois(browser_registry, handlers, tmp_path):
    hooks = bh.BrowserHooks(); hooks.install(handlers(), str(tmp_path)); hooks.install(handlers(), str(tmp_path))
    assert len(browser_registry.providers) == 1
    hooks.uninstall(); assert browser_registry.providers == []
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter.** **Step 4 :** → PASS.
- [ ] **Step 5 : commit** `feat(bridge): menu contextuel de l'Explorateur sur les fichiers .py et .model3`.
- [ ] **Step 6 : fin de PR A** — `python3 -m pytest -q` vert, `SMOKE OK`, revue de branche, PR « Collections : menu contextuel (lots 5a et données du lot 4) », merge sur GO.

---

## PR B — « Gérer les collections » (lot 5b)

### Task 10 : droits, plans de membres, élargissement

**Files :** Modify `constructel_bridge/bridge_collections_model.py`, `test_bridge24_collections_model.py`

**Interfaces :**
- Consumes : Tasks 2, 4.
- Produces :
  - `@dataclass(frozen=True) Permissions(edit_settings: bool, manage_members: bool, remove_any_item: bool, delete: bool, leave: bool)` ; `permissions(c: CollectionRow) -> Permissions` — propriétaire : tout sauf `leave` ; contributeur et lecteur : `leave` seulement.
  - `@dataclass(frozen=True) SettingsForm(name, description, share_project: bool, qgis_project: Optional[str], members: tuple)` (`members` = `((login, role), …)`).
  - `@dataclass(frozen=True) SettingsPlan(update: Optional[tuple], share_project: Optional[bool], qgis_project: object, remove: tuple, contributors: tuple, readers: tuple)` — `update` = `(name, description)` si changés ; `qgis_project` = `UNCHANGED` (sentinelle du module) ou nouvelle valeur ; `contributors` / `readers` = logins ajoutés ou changés de rôle, en paquets de `MAX_LOGINS_PER_CALL`.
  - `plan_settings(before: CollectionRow, members_before: Sequence[MemberRow], form: SettingsForm) -> SettingsPlan`.
  - `is_widening(before: CollectionRow, members_before, plan: SettingsPlan) -> bool` — décision 19 : `share_project` faux → vrai ; un login **nouveau** (absent de `members_before`) dans `contributors` ou `readers` ; projet QGIS nouveau non `None` différent de l'ancien. Rien d'autre.
  - `foreign_authors(snapshot, collection_id: str, owner: str) -> list[str]` — `resource_owner_display` (à défaut `resource_owner`) des items de la collection dont l'auteur n'est pas le propriétaire, uniques, triés.

- [ ] **Step 1 : écrire les tests**

```python
@pytest.mark.parametrize("role,expected", [("owner", (True, True, True, True, False)),
                                           ("contributor", (False, False, False, False, True)),
                                           ("reader", (False, False, False, False, True))])
def test_droits_par_role(role, expected):
    assert astuple(cm.permissions(f24.collection_row(my_role=role))) == expected

def test_plan_des_membres():
    before = [f24.member("a", "reader"), f24.member("b", "contributor")]
    plan = cm.plan_settings(f24.collection_row(), before, cm.SettingsForm("C", "", False, None, (("a", "contributor"), ("c", "reader"))))
    assert (plan.contributors, plan.readers, plan.remove) == ((("a",),), (("c",),), ("b",))

@pytest.mark.parametrize("change,widens", [
    (dict(share_project=True), True), (dict(members=(("a", "reader"), ("z", "reader"))), True),
    (dict(members=(("a", "contributor"),)), False), (dict(qgis_project="Tracé Ixelles"), True),
    (dict(name="Autre nom"), False)])
def test_elargissement_decision_19(change, widens):
    before = f24.collection_row(share_project=False, attached_qgis_project=None, name="C")
    form = replace(cm.SettingsForm("C", "", False, None, (("a", "reader"),)), **change)
    plan = cm.plan_settings(before, [f24.member("a", "reader")], form)
    assert cm.is_widening(before, [f24.member("a", "reader")], plan) is widens

def test_qgis_change_de_projet_elargit_detacher_non(): ...
def test_auteurs_etrangers_nommes():
    snap = f24.snapshot(items=[f24.item_row(collection_id="c1", resource_owner="jlemaire", resource_owner_display="J. Lemaire"),
                               f24.item_row(collection_id="c1", resource_owner="moi"), f24.item_row(collection_id="c2", resource_owner="x")])
    assert cm.foreign_authors(snap, "c1", "moi") == ["J. Lemaire"]
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter.** **Step 4 :** → PASS.
- [ ] **Step 5 : commit** `feat(bridge): droits, plans de membres et détection de l'élargissement d'une collection (décision 19)`.

---

### Task 11 : dialogue « Gérer les collections »

**Files :** Create `constructel_bridge/bridge_collections_manage.py`, `constructel_bridge_tests/test_bridge24_collections_manage.py` ; Modify `smoke_real_qt.py`, `i18n/translations.py`, `test_bridge24_i18n.py`

**Interfaces :**
- Consumes : Tasks 5 (`PeoplePicker` à rôles), 10.
- Produces :
  - `@dataclass ManageCallbacks(save: Callable[[str, SettingsForm], None], delete: Callable[[str], None], leave: Callable[[str], None], remove_item: Callable[[str, str], None], acknowledge: Callable[[str, str], None], update_resource: Callable[[str], None], members: Callable[[str], Optional[list]], search: Callable)`.
  - `CollectionManageDialog(snapshot: CollectionsSnapshot, selected_id: Optional[str], projets: Sequence[ProjetInfo], qgis_projects: Sequence[str], callbacks: ManageCallbacks, parent=None)` :
    - en tête, combo « Collection » (toutes les collections visibles, triées ; changement → contenu rechargé) et rappel « Visible de : … » ;
    - « Réglages » : nom, description, « Projet métier » **grisé** (fixé à la création, décision 18), case « Partager avec tous les ayants droit » (présente si projet métier), « Projet QGIS » (combo des projets modifiables + « (aucun) » ; valeur courante ajoutée si elle n'y est pas) ; éditables selon `permissions().edit_settings`, sinon lecture seule ;
    - « Lecteurs et contributeurs » (propriétaire seul) : liste chargée par `callbacks.members(id)` (ligne : nom, unité, rôle modifiable, « Retirer », mention « sans droit sur le projet métier » si `operant` faux) ; `PeoplePicker` pour ajouter ; `None` → libellé `coll.members_error`, section inactive ;
    - « Ressources » : une ligne par item visible (nom, auteur, « v{version} · {date} · {sha court} » où le sha court = 12 premiers caractères — la base ne garde que la version courante), boutons selon droits : « Mettre à jour… » (auteur), « Retirer de la collection » (auteur ou propriétaire), « J'ai vu » (auteur, si `widened`) avec le badge « visibilité élargie » ;
    - pied : « Enregistrer » (propriétaire), « Supprimer la collection » (propriétaire), « Quitter la collection » (membre), « Fermer ».
    - `form() -> SettingsForm` ; `reload(snapshot, selected_id)` ; taille voulue (900, 640) bornée par `fitted_size`.

- [ ] **Step 1 : écrire les tests** (doublures)

```python
def test_proprietaire_tout_editable_projet_metier_grise(manage):
    d = manage.open(my_role="owner", projet_code="GOFIBER")
    assert not d.projet_combo.isEnabled() and d.share_check.isEnabled() and d.save_button.isVisible()
    assert d.delete_button.isVisible() and not d.leave_button.isVisible()

def test_contributeur_lecture_seule_peut_quitter(manage):
    d = manage.open(my_role="contributor")
    assert not d.name_edit.isEnabled() and not d.members_box.isVisible() and d.leave_button.isVisible()

def test_lecteur_voit_seulement(manage): ...
def test_ressources_boutons_selon_l_auteur(manage):
    d = manage.open(my_role="contributor", items=[f24.item_row(resource_id="r1", is_mine=True, widened=True),
                                                  f24.item_row(resource_id="r2", is_mine=False)])
    assert d.row_buttons("r1") == [tr("coll.res_update"), tr("coll.res_remove"), tr("coll.res_ack")] and d.row_buttons("r2") == []

def test_membres_illisibles_message_sans_plantage(manage): ...
def test_changer_de_collection_recharge(manage): ...
def test_formulaire(manage): ...                                        # SettingsForm attendu après saisie
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter** ; `smoke_collection_manage()` dans `smoke_real_qt.py` : propriétaire, contributeur et lecteur, avec items dont un `widened`. **Step 4 :** pytest → PASS ; `SMOKE OK`.
- [ ] **Step 5 : commit** `feat(bridge): dialogue Gérer les collections (réglages, lecteurs et contributeurs, ressources)`.

---

### Task 12 : flux de gestion et entrée « Gérer les collections Bridge… »

**Files :** Modify `constructel_bridge/bridge_collections.py`, `bridge_toolbox_hooks.py` (aucun changement de mécanisme : `manage` renseigné), `bridge_plugin.py`, `test_bridge24_collections_controller.py`, `test_bridge24_toolbox_hooks.py`, `test_bridge24_browser_hooks.py`, `i18n/translations.py`

**Interfaces :**
- Consumes : Tasks 6, 10, 11.
- Produces — `CollectionsController.manage(collection_id: Optional[str] = None)` :
  - mêmes gardes que `publish` (connexion, nominatif, `caps.manage`) ; `refresh()` ; aucune collection visible → message `coll.none_visible` et proposition de `new_collection()` ;
  - **Enregistrer** : `plan_settings` ; si `is_widening` et `foreign_authors` non vide → `ask(tr("coll.widen_title"), tr("coll.widen_confirm", authors=", ".join(...)))`, refus → aucun appel ; puis `apply_steps` dans **cet ordre** : `update_collection` (version attendue = celle de l'instantané ; elle doit précéder les autres, qui incrémentent la version), `set_share_project`, `set_qgis_project`, `members_remove`, `members_set` contributeurs, `members_set` lecteurs ; refus → `outcome_message` (conflit : `coll.err_conflict` invitant à rouvrir) ; dans tous les cas `refresh()` puis `reload` du dialogue ;
  - **Supprimer** : confirmation `coll.delete_confirm` (« Les ressources restent dans « Mes ressources » ») bouton par défaut Non, puis `delete_collection` ;
  - **Quitter** : confirmation `coll.leave_confirm` (« Vos ressources seront retirées de cette collection ») puis `leave` ;
  - **Retirer** : `item_remove` ; **J'ai vu** : `item_acknowledge` ; **Mettre à jour…** : fichier du lien (`links.path_of`) s'il existe, sinon `QFileDialog` filtré `*.py *.model3`, puis `publish(source)` en mode mise à jour ;
  - après toute écriture réussie : listeners notifiés (le dock relit, Task 16).
- `ToolboxHandlers.manage = lambda: controller.manage()` dans `_install_collections` : l'entrée apparaît dans la boîte à outils et l'Explorateur.

- [ ] **Step 1 : écrire les tests**

```python
def test_elargissement_avec_auteurs_etrangers_demande_confirmation(ctl):
    ctl.snapshot_is(collections=[f24.collection_row(id="c1", my_role="owner", owner="moi", version=4)],
                    items=[f24.item_row(collection_id="c1", resource_owner="jlemaire", resource_owner_display="J. Lemaire")])
    ctl.ask_answer = False
    ctl.manage_save("c1", share_project=True)
    assert "J. Lemaire" in ctl.asked[-1][1] and ctl.store.writes() == []

def test_ordre_des_appels_mise_a_jour_d_abord(ctl):
    ctl.ask_answer = True
    ctl.manage_save("c1", name="Outils GoFiber 2", share_project=True, members=(("z", "contributor"),))
    assert [name for name, *_ in ctl.store.writes()] == ["update_collection", "set_share_project", "members_set"]
    assert ctl.store.calls_of("update_collection")[0][-1] == 4

def test_sans_auteur_etranger_pas_de_confirmation(ctl): ...
def test_suppression_confirmee_dit_que_les_ressources_restent(ctl): ...
def test_quitter_confirme(ctl): ...
def test_conflit_de_version_relit_et_signale(ctl): ...
def test_mettre_a_jour_depuis_le_lien_sinon_choix_de_fichier(ctl, tmp_path): ...
def test_entree_gerer_dans_la_boite_a_outils_et_l_explorateur(toolbox_cpp, browser, plugin): ...
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter** ; clés `coll.widen_*`, `coll.delete_confirm`, `coll.leave_confirm`, `coll.none_visible`, `coll.err_conflict`. **Step 4 :** → PASS ; `SMOKE OK`.
- [ ] **Step 5 : commit** `feat(bridge): gérer une collection — enregistrer, avertissement d'élargissement, quitter, supprimer ; entrée Gérer les collections Bridge…`.
- [ ] **Step 6 : fin de PR B** — suite verte, `SMOKE OK`, revue, PR « Collections : gestion (lot 5b) », merge sur GO.

---

## PR C — « Dock par collection et confiance » (lot 4 et partie dock de 5a / 5b)

### Task 13 : copie locale des ressources partagées, index, confiance

**Files :** Create `constructel_bridge/bridge_resources_shared.py`, `constructel_bridge_tests/test_bridge24_resources_shared.py`

**Interfaces :**
- Consumes : Task 2 (`SharedResourceRow`, `FetchResult`, `CollectionsSnapshot`) ; `bridge_resources_catalog` (`copy_dir`, `verified_copy`, `safe_member_path`, `tree_content_sha256`, `CatalogueError`, `STAGING`, `_remove` → rendre public sous `remove_tree`).
- Produces :
  - `shared_root(profile_dir) -> Path` (`…/constructel_bridge/resources/shared`) ; `main_name(kind) -> str` (`"script.py"` | `"model.model3"`).
  - `write_copy(root: Path, resource_id: str, fetched: FetchResult) -> Path` — écriture dans `.staging/<uuid>` (chemins par `safe_member_path`, refus `unsafe`), `tree_content_sha256 == fetched.sha256` sinon `CatalogueError("hash_mismatch")`, puis renommage vers `copy_dir(root, id, sha)` ; staging toujours nettoyé.
  - `@dataclass(frozen=True) SharedEntry(row: SharedResourceRow, local_sha: str, trusted_self: bool, state: str, reason: str)` (états `ok` | `unavailable`, raisons `""`, `hash`, `unsafe`, `vanished`, `altered`).
  - `@dataclass(frozen=True) SharedIndex(read_at: str, login: str, entries: tuple, collections: tuple, items: tuple)` ; `read_shared_index(root) -> Optional[SharedIndex]` (ne lève jamais) ; `write_shared_index(root, index)` (`.tmp` puis `os.replace`).
  - `sync_shared(root, snapshot, fetch: Callable[[str], Optional[FetchResult]], previous: Optional[SharedIndex], now: str, login: str) -> SharedSyncResult(index: SharedIndex, keep: dict)` — copie vérifiée présente pour l'empreinte listée → aucun fetch ; sinon fetch : `None` → entrée retirée (ressource disparue entre la liste et la récupération) ; empreinte récupérée ≠ listée → l'entrée prend **version et empreinte récupérées** et `trusted_self = False` ; sinon `trusted_self = (row.updated_by_user_id is not None and row.updated_by_user_id == row.session_user_id)`. Échec d'écriture → copie précédente vérifiée gardée si elle existe (état `ok`, version précédente), sinon `unavailable`. Index écrit à la fin.
  - `purge_shared(root, keep: dict) -> None` — identifiants absents de `keep` et anciennes versions supprimés (patron `catalogue.purge`).
  - `TRUST_PREFIX = "constructel_bridge/resources/trust/"` ; `trust_state(entry: SharedEntry, accepted_sha: Optional[str]) -> str` — `"trusted"` si modèle, `trusted_self`, ou `accepted_sha == entry.local_sha` ; sinon `"pending"`.
  - `shared_algorithm_name(resource_id: str, name: str) -> str` — `"r" + uuid.UUID(resource_id).hex + "_" + slug(name)` (slug : minuscules, tout caractère hors `[a-z0-9_]` → `_`, `_` en tête et en queue retirés ; vide → `"alg"`).
  - `@dataclass(frozen=True) LoadableShared(entry: SharedEntry, path: Path, kind: str)` ; `plan_shared(index, root, accepted: Callable[[str], Optional[str]]) -> tuple[list, frozenset, dict]` — (chargeables : modèles et scripts `trusted` dont la copie vérifie, identifiants `pending`, `{id: "altered"}`).

- [ ] **Step 1 : écrire les tests**

```python
RID = "06290000-0000-4000-8000-000000000603"
SHA = "fccd4c87fbd1124cebce6204f06d08b132b3ce507be0aecc76ffc1ced96db7ba"

def test_copie_ecrite_et_verifiee(tmp_path):
    path = sh.write_copy(tmp_path, RID, store.FetchResult(1, SHA, (("script.py", b"x = 1\n"),)))
    assert path == tmp_path / RID / SHA[:16] and (path / "script.py").read_bytes() == b"x = 1\n"

def test_empreinte_non_conforme_rien_ecrit(tmp_path):
    with pytest.raises(cat.CatalogueError):
        sh.write_copy(tmp_path, RID, store.FetchResult(1, "0" * 64, (("script.py", b"x = 1\n"),)))
    assert not (tmp_path / RID).exists() and not any((tmp_path / cat.STAGING).iterdir())

def test_chemin_piege_refuse(tmp_path): ...                          # ("../x.svg", b"") -> CatalogueError unsafe

def test_version_changee_entre_liste_et_fetch(tmp_path):
    row = f24.resource_row(id=RID, version=1, sha256="1" * 64, updated_by_user_id="u-autre", session_user_id="u-moi")
    fetched = store.FetchResult(2, SHA, (("script.py", b"x = 1\n"),))
    result = sh.sync_shared(tmp_path, f24.snapshot(resources=[row]), lambda rid: fetched, None, "t", "moi")
    entry = result.index.entries[0]
    assert (entry.local_sha, entry.row.version, entry.trusted_self) == (SHA, 2, False)
    assert sh.trust_state(entry, "1" * 64) == "pending"

def test_ressource_disparue_entre_liste_et_fetch(tmp_path): ...       # fetch -> None : entrée absente de l'index
def test_empreinte_inchangee_aucun_fetch(tmp_path): ...
def test_index_relu_et_login(tmp_path): ...                           # aller-retour ; "{" -> None
def test_purge(tmp_path): ...

@pytest.mark.parametrize("kind,self_,accepted,expected", [
    ("model", False, None, "trusted"), ("script", True, None, "trusted"), ("script", False, SHA, "trusted"),
    ("script", False, "1" * 64, "pending"), ("script", False, None, "pending")])
def test_confiance_par_version(kind, self_, accepted, expected): ...

def test_identifiant_stable_independant_du_proprietaire():
    assert sh.shared_algorithm_name(RID, "Export B1!") == "r06290000000040008000000000000603_export_b1"

def test_plan_scripts_approuves_seulement(tmp_path): ...              # pending exclu, modèle inclus, copie modifiée -> altered
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter.** **Step 4 :** → PASS.
- [ ] **Step 5 : commit** `feat(bridge): copie locale vérifiée des ressources partagées, index hors connexion, confiance par version`.

---

### Task 14 : fournisseur « Constructel » — ressources partagées

**Files :** Modify `constructel_bridge/bridge_resources_provider.py`, `stubs/qgis/core.py` ; Create `constructel_bridge_tests/test_bridge24_resources_provider_shared.py`

**Interfaces :**
- Consumes : Task 13.
- Produces :
  - `ConstructelProvider.set_shared_plan(plan: Sequence[LoadableShared])` ; `loadAlgorithms` charge le catalogue **puis** les ressources partagées ; rapport `load_report()` indexé `"catalogue-id"` (inchangé) et `"shared:<resource_id>"`.
  - Script : empreinte de la copie recalculée juste avant l'import (`tree_content_sha256(path) == entry.local_sha`, sinon erreur « copie modifiée », rien n'est importé) ; module `constructel_bridge_shared_<uuid hex>_<sha[:12]>` ; chaque classe `QgsProcessingAlgorithm` du script est enveloppée par une sous-classe dynamique dont `name()` rend `shared_algorithm_name(id, name d'origine)` et `createInstance()` rend une instance de cette sous-classe (instanciation en échec → erreur de la ressource, journalisée) ; `displayName()` inchangé.
  - Modèle : `QgsProcessingModelAlgorithm().fromFile(model.model3)` puis `setName(shared_algorithm_name(id, alg.name()))`.
- Stubs : `QgsProcessingAlgorithm.createInstance()` (`type(self)()`), `QgsProcessingModelAlgorithm.setName()`.

- [ ] **Step 1 : écrire les tests**

```python
def test_script_a_approuver_jamais_importe(tmp_path, provider):
    sentinel = tmp_path / "importe"
    plan_trusted, pending = make_shared(tmp_path, script_writing(sentinel), trusted=False)
    provider.set_shared_plan(plan_trusted); provider.refreshAlgorithms()
    assert not sentinel.exists() and RID in pending

def test_script_approuve_identifiant_stable_et_createInstance(tmp_path, provider):
    plan, _ = make_shared(tmp_path, SCRIPT_EXPORT_B1, trusted=True)
    provider.set_shared_plan(plan); provider.refreshAlgorithms()
    alg = registry().algorithmById(f"constructel:r{UUID(RID).hex}_export_b1")
    assert alg is not None and alg.createInstance().name() == alg.name() and alg.displayName() == "Export B1"

def test_copie_modifiee_apres_le_plan_rien_importe(tmp_path, provider): ...
def test_meme_nom_chez_deux_auteurs_deux_identifiants(tmp_path, provider): ...
def test_modele_renomme_stable(tmp_path, provider): ...
def test_catalogue_toujours_charge(tmp_path, provider): ...           # non-régression lot 2
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter.** **Step 4 :** → PASS ; `test_bridge23_resources_provider.py` vert.
- [ ] **Step 5 : commit** `feat(bridge): fournisseur Constructel — ressources partagées approuvées, identifiants stables indépendants du propriétaire`.

---

### Task 15 : dock groupé par collection

**Files :** Modify `constructel_bridge/bridge_resources_model.py`, `bridge_resources_dock.py`, `bridge_resources.py` (`install` passe `self.on_action` ; routage minimal `run` / `view_code` / `details` comme au lot 2, le reste en Task 16), `smoke_real_qt.py`, `i18n/translations.py`, `test_bridge23_resources_model.py` (ordre des groupes), `test_bridge23_resources_dock.py` (signature) ; Create `constructel_bridge_tests/test_bridge24_resources_dock_collections.py`

**Interfaces :**
- Consumes : Tasks 4 (`visibility_parts`), 13.
- Produces (modèle, sans Qt) :
  - `GROUP_ORDER = ("catalogue", "collection_attached", "collection", "mine")` ; `GroupInput` et `DockGroup` gagnent `collection_id: str = ""` et `parts: tuple = ()` ; `build_groups` ne dédoublonne plus qu'**à l'intérieur** d'un groupe (une ressource présente dans deux collections apparaît dans chacune, spec § 6.6) ; un groupe vide est retiré **sauf** un groupe de collection dont `my_role` est `owner` ou `contributor` (on doit pouvoir y ajouter et la gérer).
  - `ResourceRow` gagne `origin: str = "catalogue"`, `resource_id: str = ""`, `collection_id: str = ""`, `owner_display: str = ""`, `is_mine: bool = False`, `widened: bool = False`, `trust: str = ""` ; états partagés `ok`, `pending`, `unavailable` (raisons `offline_missing`, `altered`, `load_error`, `hash`).
  - `shared_groups(index: Optional[SharedIndex], loads: dict, pending: frozenset, altered: dict, opened_qgis_project: Optional[str]) -> list[GroupInput]` — une entrée par collection visible (titre = nom, `parts` = `visibility_parts`) : `collection_attached` si `attached_qgis_project == opened_qgis_project`, sinon `collection`, triées par `sort_key(name)` ; lignes = items opérants ou à moi dont la ressource est dans l'index ; `detail` = `"v{version} · {owner_display}"` ; groupe `mine` (« Mes ressources hors collection ») = ressources `is_owner` sans collection.
  - `row_actions(row: ResourceRow, group: DockGroup) -> tuple[str, ...]` — clés parmi `run`, `view_code`, `details`, `update`, `add_to_collection`, `remove_from_collection`, `acknowledge`, `delete_resource` : catalogue → `run, view_code, details` ; partagée → `run, view_code, details`, plus si `is_mine` : `update`, `add_to_collection`, `delete_resource`, et dans une collection `remove_from_collection` (aussi pour le propriétaire de la collection), `acknowledge` si `widened`.
  - `group_actions(group: DockGroup) -> tuple[str, ...]` — collection → `manage`, `new_collection` ; `mine` → `add_file`, `new_collection` ; catalogue → `()`.
- Vue : en-tête de collection « {nom} · {parts traduites} » avec un `QToolButton` ⚙ (colonne 3, info-bulle `res.manage_collection`) ; `setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)` ; menu construit à partir de `row_actions` / `group_actions` (une chaîne `if` littérale par clé) ; la charge utile de chaque élément est retrouvée par une **clé chaîne** (`item.setData(0, Qt.ItemDataRole.UserRole, key)` et dictionnaire `key → (row, group)`), jamais en hachant un `QTreeWidgetItem` (plantage 2.0.0) ; badge « visibilité élargie » dans la colonne d'état ; bouton « + Nouvelle collection » sous l'arbre (visible si `DockView.can_create`). `ResourcesDock.__init__` reçoit `on_action: Callable[[str, object, object], None]` (clé, ligne ou `None`, groupe) à la place d'`on_details` seul ; `DockView` gagne `can_create: bool = False`.

- [ ] **Step 1 : écrire les tests**

```python
def test_ordre_rattachee_au_projet_ouvert_en_tete():
    groups = rm.build_groups([CATALOGUE] + rm.shared_groups(INDEX_3_COLLECTIONS, {}, frozenset(), {}, "Tracé Ixelles"))
    assert [(g.key, g.title_param) for g in groups][:3] == [("catalogue", ""), ("collection_attached", "Tracé Ixelles"),
                                                          ("collection", "Mes brouillons")]

def test_meme_ressource_dans_deux_collections():
    groups = rm.build_groups(rm.shared_groups(index_with(r1_in=("c1", "c2")), {}, frozenset(), {}, None))
    assert [g.collection_id for g in groups if any(r.resource_id == "r1" for r in g.rows)] == ["c1", "c2"]

def test_collection_vide_proprietaire_gardee_lecteur_masquee(): ...
def test_mes_ressources_hors_collection(): ...
def test_etat_a_approuver_et_badge_elargi_pour_moi_seulement(): ...
def test_actions_de_ligne_et_d_en_tete():
    assert rm.row_actions(row(origin="shared", is_mine=True, widened=True, collection_id="c1"), group("collection")) == \
        ("run", "view_code", "details", "update", "add_to_collection", "delete_resource", "remove_from_collection", "acknowledge")
    assert rm.group_actions(group("mine")) == ("add_file", "new_collection")

def test_vue_menu_contextuel_et_engrenage(dock):  ...                 # doublures : ⚙ appelle on_action("manage", None, group)
def test_recherche_traverse_les_collections(): ...
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter** ; adapter le test du lot 2 sur l'ordre des groupes ; `smoke_resources()` rend un dock avec catalogue, deux collections (dont une vide au propriétaire), « Mes ressources hors collection », une ligne `pending` et une `widened`, ouvre le menu contextuel d'une ligne et d'un en-tête sans l'exécuter (`menu` construit puis fermé). **Step 4 :** pytest → PASS ; `SMOKE OK`.
- [ ] **Step 5 : commit** `feat(bridge): dock Ressources groupé par collection (engrenage, menu contextuel, badge visibilité élargie)`.

---

### Task 16 : contrôleur du dock — lecture partagée et actions

**Files :** Modify `constructel_bridge/bridge_resources.py`, `bridge_plugin.py` ; Create `constructel_bridge_tests/test_bridge24_resources_sync.py`

**Interfaces :**
- Consumes : Tasks 6, 12 à 15.
- Produces :
  - `ResourcesController.set_collections(controller: Optional[CollectionsController], fetch: Callable[[str], Optional[FetchResult]], login: Callable[[], str])` — appelé par `_install_collections` ; `fetch` = `plugin._db_read(lambda c: collections_store.fetch_resource(c, rid, log))`.
  - `request_sync(reason)` : **avant** de lancer la tâche du catalogue, dans le fil de l'interface, si un contrôleur est posé : `snapshot = collections.refresh()` ; non `None` → `sync_shared(...)` (fetch des seules versions changées), `self._shared_index` mis à jour, `_reload_provider()` (plan partagé inclus dans la clé `_plan_key`), puis `purge_shared(keep)` ; `None` (login partagé, sans capacité, hors connexion) → index précédent conservé et lu hors connexion (`res.status_offline`), aucune boîte.
  - `_render()` : groupes du catalogue **et** `shared_groups(self._shared_index, loads, pending, altered, self._opened_qgis_project)` ; `DockView.can_create = collections.available()`.
  - `set_opened_qgis_project(name: Optional[str])` — rendu seul, aucune requête ; appelé par le plugin là où `_opened_qgis_project` change (ouverture, enregistrement, détachement, nouveau projet).
  - `catalogue_algorithm_names() -> frozenset` (utilisé par Task 7).
  - Actions du dock (`on_action`) : `run` (Task 17 pour une ressource à approuver), `view_code` / `details` (copie partagée en lecture seule, `ResourceDetailsDialog` avec la source « collection » et l'auteur), `update` (fichier du lien sinon choix de fichier → `collections.publish`), `add_to_collection` (même source, mode ajout ou « Ajouter aussi à »), `remove_from_collection`, `acknowledge`, `delete_resource` (confirmation nommant les collections, `store.delete_resource`, `links.forget`), `manage` (`collections.manage(group.collection_id)`), `new_collection`, `add_file` (choix de fichier `*.py *.model3` → `source_from_file` → `publish`).
  - `CollectionsController.add_listener(lambda: resources.request_sync("refresh"))` : le dock relit après chaque écriture.

- [ ] **Step 1 : écrire les tests** (patron `test_bridge23_resources_wiring.ctl` + contrôleur de collections factice)

```python
def test_connexion_lit_les_collections_avant_le_catalogue_et_fetch_les_seuls_changements(ctl, tmp_path):
    ctl.collections.snapshots = [f24.snapshot(resources=[R1_V1, R2_V1])]
    ctl.request_sync("connect")
    assert ctl.fetched == [R1_V1.id, R2_V1.id]
    ctl.collections.snapshots = [f24.snapshot(resources=[R1_V1, R2_V2])]
    ctl.clock.t += 120; ctl.request_sync("refresh")
    assert ctl.fetched[2:] == [R2_V2.id]

def test_login_partage_ou_base_628_catalogue_seul_sans_erreur(ctl): ...   # refresh() -> None : aucun groupe partagé, aucune boîte
def test_hors_connexion_index_precedent(ctl): ...
def test_ressource_retiree_disparait_du_fournisseur_et_de_la_copie(ctl, tmp_path): ...
def test_projet_qgis_ouvert_rend_sans_requete(ctl): ...
def test_actions_du_dock_routees_vers_le_controleur(ctl): ...          # manage(c1), new_collection(), publish(source), delete confirmé
def test_ecriture_relance_la_lecture(ctl): ...
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter.** **Step 4 :** → PASS ; suite complète verte.
- [ ] **Step 5 : commit** `feat(bridge): dock — lecture des collections et ressources partagées, copie locale, actions de collection`.

---

### Task 17 : confiance par version — dialogue et exécution

**Files :** Modify `constructel_bridge/bridge_resources_dock.py`, `bridge_resources.py`, `smoke_real_qt.py`, `i18n/translations.py` ; Create `constructel_bridge_tests/test_bridge24_resources_trust.py`

**Interfaces :**
- Consumes : Tasks 13 à 16.
- Produces :
  - `TrustDialog(parent, row: ResourceRow, author: str, version_date: str, collections: Sequence[str])` — sous-classe de `ResourceDetailsDialog` (code complet en lecture seule, liste des joints) ; en tête l'avertissement `res.trust_warning` (« Ce script a été écrit par {author}. Il ne s'exécutera qu'après votre accord pour cette version. »), auteur, date, collections, empreinte ; boutons « Faire confiance à cette version » (accept) et « Annuler » (défaut).
  - `ResourcesController.run(row, algorithm_id)` : ligne `trust == "pending"` → `TrustDialog` ; accepté → `QgsSettings().setValue(TRUST_PREFIX + row.resource_id, row.sha256)` (empreinte de la **copie**), `_reload_provider()`, puis exécution (identifiant stable relu dans le rapport du fournisseur) ; refusé → rien n'est importé ni exécuté.
  - `accepted(resource_id) -> Optional[str]` lu dans `QgsSettings` (passé à `plan_shared`).

- [ ] **Step 1 : écrire les tests**

```python
def test_refus_rien_importe_rien_execute(ctl, tmp_path):
    ctl.trust_answer = False
    ctl.run(pending_row(sentinel=tmp_path / "importe"), "constructel:…")
    assert not (tmp_path / "importe").exists() and ctl.executed == []

def test_acceptation_memorisee_par_empreinte_puis_execution(ctl, tmp_path):
    ctl.trust_answer = True
    ctl.run(pending_row(sha=SHA), None)
    assert QgsSettings().value(sh.TRUST_PREFIX + RID) == SHA and ctl.executed == [f"constructel:r{UUID(RID).hex}_export_b1"]

def test_nouvelle_version_redevient_a_approuver(ctl): ...
def test_ma_version_sans_dialogue(ctl): ...
def test_modele_d_autrui_sans_dialogue(ctl): ...
```

- [ ] **Step 2 :** → FAIL. **Step 3 : implémenter** ; `smoke_trust()` dans `smoke_real_qt.py`. **Step 4 :** pytest → PASS ; `SMOKE OK`.
- [ ] **Step 5 : commit** `feat(bridge): confiance par version des scripts partagés (dialogue, acceptation par empreinte)`.

---

### Task 18 : revue i18n, version 2.4.0, vérification finale

**Files :** Modify `constructel_bridge/metadata.txt`, `i18n/translations.py`, `test_bridge24_i18n.py`, `test_bridge23_i18n.py`

**Interfaces :**
- Consumes : toutes les tâches.
- Produces : `version=2.4.0` ; entrée de changelog ASCII sur une ligne, en tête, commençant par `changelog=v2.4.0 - feat(plugin): collections de ressources` et citant : les quatre entrées du menu contextuel (boîte à outils QGIS 3.28 à 4.99, Explorateur, dock), la création et la gestion des collections (projet métier fixé à la création, Partager avec tous les ayants droit, lecteurs et contributeurs, avertissement d'élargissement, quitter, supprimer sans supprimer les ressources), le dock par collection (rattachée au projet QGIS ouvert en tête, Mes ressources hors collection, badge visibilité élargie, J'ai vu), la confiance par version, la copie locale hors connexion, login nominatif exigé, base sans migration 629 : fonctions masquées, et « Cote serveur : migration Farois 629 (apres 628), a deployer avant de publier le Bridge 2.4.0 ».

- [ ] **Step 1 : tests** — `test_bridge24_i18n.py` : `KEYS_24` complet (toutes les clés ajoutées par les Tasks 4 à 17), `MODULES_24` = modules Qt du lot (`bridge_collections_dialogs.py`, `bridge_collections_manage.py`, `bridge_collections.py`, `bridge_toolbox_hooks.py`, `bridge_browser_hooks.py`, `bridge_resources_dock.py`, `bridge_resources.py`), `PURE_MODULES_24` (Global Constraints) ; libellés exacts des quatre entrées de menu dans les trois langues (tableau des Global Constraints) ; `"\nversion=2.4.0\n" in meta` et entrée `v2.4.0` ASCII sur une ligne avant `v2.3.0`. `test_bridge23_i18n.py` : l'assertion de version devient « l'entrée `v2.3.0` est présente », la suite inchangée.
- [ ] **Step 2 :** `python3 -m pytest -q` → vert (attendu : 1958 + nouveaux tests, 1 skipped).
- [ ] **Step 3 :** `QT_QPA_PLATFORM=offscreen python3 plugin-repo/packages/constructel_bridge_tests/smoke_real_qt.py` → `SMOKE OK` avec `collections_dialogs`, `collection_manage`, `trust` et `resources` dans le relevé.
- [ ] **Step 4 : commit** `chore(bridge): version 2.4.0 préparée (collections de ressources), revue i18n`.
- [ ] **Step 5 : fin de PR C** — revue de branche, PR « Collections : dock par collection et confiance (lot 4) », merge sur GO. Avant toute publication (hors de ce plan) : 629 jouée en prod, essai manuel sur QGIS 3.28 et 4.4 réels (menu de la boîte à outils sur un script, un modèle, un modèle du projet ; Explorateur sur un `.py` et un `.model3`), fumée Qt réel, `release.py` sur GO de Simon.

---

## Décisions prises dans ce plan (à vérifier par Simon)

1. **Ordre de livraison** : la couche de données du lot 4 (lecture des collections et ressources) passe en tête de la PR A pour que le menu contextuel (5a) arrive d'abord ; la gestion (5b) suit, le dock par collection et la confiance (reste du lot 4) viennent en dernier. Aucune ressource d'autrui n'est chargée avant la PR C : rien à approuver avant elle.
2. **Libellés** suffixés « Bridge » sur les quatre entrées (le menu de la boîte à outils est partagé avec QGIS et les autres extensions) ; « Mettre à jour dans Bridge… » remplace l'ajout quand la ressource est déjà publiée (deux actions complémentaires, pas un libellé changeant : l'API 4.4 fixe le nom au constructeur).
3. **« Nouvelle collection… » depuis un outil** crée la collection puis rouvre « Ajouter » (ou « Mettre à jour », avec « Ajouter aussi à ») présélectionné sur elle.
4. **Mêmes trois entrées dans l'Explorateur** que dans la boîte à outils.
5. **Login partagé** : les entrées restent visibles (connecté, base 629) et expliquent au clic qu'il faut le login nominatif ; hors connexion ou base sans 629, elles sont absentes.
6. **Base 628 seule = aucune fonction collections** (le contrat 629 parle de « Mes ressources » seules ; aucun client n'a écrit en 628, la liste serait vide et l'écriture 628 a une autre signature).
7. **« Ajouter » exige une collection** ; une ressource sortie de toutes ses collections reste dans « Mes ressources hors collection » (dock).
8. **Versions** : la base ne garde que la version courante ; le dialogue de gestion affiche version, date, auteur, empreinte courte de celle-ci, pas d'historique.
9. **« Quitter la collection »** offert aux lecteurs comme aux contributeurs (la fonction 629 l'accepte pour tout membre ; la spec § 6.5 ne le cite que pour le contributeur).
10. **Identifiant d'algorithme partagé** : `constructel:r<uuid sur 32 hexadécimaux>_<nom de l'algorithme>` (stable d'un poste à l'autre, indépendant du propriétaire, unique ; long mais seulement visible dans les modèles).
11. **Outils de la boîte à outils exclus** : fournisseurs autres que `script`, `model`, `project` ; scripts dont le nom est celui d'un outil du catalogue (doublon Resource Sharing) ; fichiers sous `resource_sharing/` ou sous la copie locale du Bridge. Une ressource à moi chargée par le fournisseur « Constructel » ne propose pas « Mettre à jour » dans la boîte à outils (on met à jour depuis son fichier, l'Explorateur ou le dock).
12. **Lectures dans le fil de l'interface** (comme le reste du Bridge, reconnexion comprise) ; seuls les contenus des versions changées sont récupérés. Si la liste devient longue, déplacer les récupérations dans une tâche avec une seconde connexion serait un lot à part.
13. **Collection vide** gardée dans le dock pour son propriétaire et ses contributeurs (pour y ajouter et la gérer), masquée pour un lecteur.
