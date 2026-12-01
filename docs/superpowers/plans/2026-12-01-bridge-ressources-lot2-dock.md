# Panneau Ressources — lot 2 : copie locale, fournisseur « Constructel », dock du catalogue — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** Constructel Bridge 2.3.0 lit le catalogue HTTP `resource-repo`, en garde une copie locale vérifiée par empreinte, enregistre un fournisseur Processing « Constructel » (identifiants `constructel:<nom>`) et montre le catalogue dans un dock « Ressources Constructel », hors connexion compris, avec les doublons Resource Sharing signalés.

**Architecture :** trois modules sans Qt testables sans QGIS : `bridge_resources_catalog.py` (empreinte, `metadata.ini`, extraction sûre, index, synchronisation à `fetch` injecté), `bridge_resources_model.py` (groupes et lignes du dock, états, doublons, filtre `projets=`, ligne d'état). Côté QGIS : `bridge_resources_provider.py` (fournisseur Processing, n'importe un script qu'après vérification de l'empreinte de sa copie locale), `bridge_resources_dock.py` (dock et dialogue Détails), `bridge_resources.py` (contrôleur : QgsTask de synchronisation, rafraîchissement du fournisseur, purge, rendu). `bridge_plugin.py` ne fait que câbler (menu, barre d'outils, identité à la connexion, unload). Le dock est rendu à partir d'une liste ordonnée de groupes (`GROUP_ORDER`) : le lot 4 y ajoute ses groupes sans toucher à la vue.

**Tech Stack :** Python 3.9+ (stdlib : `hashlib`, `zipfile`, `configparser`, `json`, `importlib`), PyQGIS 3.28 → 4.99 (Qt5/Qt6), pytest sur les stubs `qgis` et les doublures `fakes_widgets.py`, PyQt5 hors écran pour la fumée Qt réel.

**Spec :** `docs/superpowers/specs/2026-12-01-bridge-ressources-processing-design.md` (§ 2, 4, 5, 8.2, 8.4, 8.5, 8.6 premier point, 8.8 « Doublons », 9 ligne 2, 11). Conventions : `docs/superpowers/specs/2026-11-19-bridge-2.1-design.md` § 5. Format du catalogue : `README.md` § « Format du catalogue (Bridge) » et `resource-repo/package_collection.py` (lot 1, mergé en 7bd48d0).

## Amendements de Simon (01/12) — prioritaires sur tout le reste du plan

- **A1 — Filtre `projets=` dans le dock ET dans la boîte à outils.** Une collection dont `projets=` n'a aucune intersection avec les projets métier de la session n'est ni affichée dans le dock ni chargée dans le fournisseur. Sans identité (pas de session nominative, registre illisible) : tout est affiché et chargé. Conséquences :
  - `visible_for(entry, projet_codes)` vit dans `bridge_resources_catalog.py` (module sans Qt) ; `bridge_resources_model` l'importe.
  - `plan_loading(index, root, projet_codes: frozenset[str] | None)` (Task 4) n'inclut que les collections `visible_for`. Test : `test_plan_loading_filtre_projets` — avec une collection `projets=("GOFIBER",)` : `projet_codes=frozenset()` → exclue ; `None` → incluse ; `frozenset({"GOFIBER"})` → incluse ; une collection sans `projets` est toujours incluse.
  - `set_identity(projet_codes)` (Task 7) mémorise l'identité, recalcule le plan, appelle `set_plan` + `refreshAlgorithms()` **sans réseau**, puis re-rend le dock. Test : `test_set_identity_recharge_fournisseur_sans_reseau` (fetch_bytes qui échoue le test ; l'algorithme `constructel:geocode_asbuilt_depth` disparaît avec `frozenset()` et revient avec `None`).
  - Un modèle qui appelle un algorithme ainsi retiré tombe sur le message `res.missing_algorithms` déjà prévu (Task 7) : comportement accepté par Simon.
- **A2 — Dossier de la copie locale nommé par les 16 premiers caractères de l'empreinte** : `<profil>/constructel_bridge/resources/catalogue/<id>/<sha256[:16]>/…` (limite de 260 caractères des chemins Windows). L'empreinte complète reste dans l'index et est recalculée sur le contenu avant chaque chargement (`verified_copy`) : aucune perte de sécurité. Test : `test_dossier_nomme_par_16_premiers_caracteres` (Task 2).
- **A3 — Spec à amender dans la même PR** (`docs/superpowers/specs/2026-12-01-bridge-ressources-processing-design.md`) : § 5 « le Bridge lit le catalogue sur `http://192.168.160.31:9080/` (port du conteneur Docker, même adresse que celle donnée à Resource Sharing par le Bridge) » ; § 7 décisions 11 (A1) et 12 (A2) datées du 01/12 ; § 8.5 chemin `<sha256[:16]>`.

## Global Constraints

- QGIS **3.28 minimum** (Python 3.9) à **4.99** (Qt5/Qt6) ; enums qualifiés (`Qt.DockWidgetArea.RightDockWidgetArea`, `QToolButton.ToolButtonPopupMode.InstantPopup`…) ; tout module nouveau commence par `from __future__ import annotations` (pas de `X | None` évalué sous 3.9).
- Textes **FR / EN / PT** dans `i18n/translations.py`, **un appel `tr` littéral par clé** (K11) : un état ou une raison se traduit par une chaîne `if` d'appels `tr("res.…")` littéraux, jamais `tr(f"res.state_{x}")`. Les modules sans Qt rendent des clés, la vue traduit.
- Logique sans Qt ni `qgis` dans `bridge_resources_catalog.py` et `bridge_resources_model.py` (importables sans les stubs). Vues Qt testées sur les doublures **et** couvertes par `smoke_real_qt.py` (dock **et** dialogue Détails).
- Mise en forme par `bridge_home_style.home_style_sheet(palette)` et `set_role` ; **aucune couleur de fond codée en dur** ; dock et dialogue utilisables en **1366×768** (dialogue borné par `bridge_qgis_dialogs.fitted_size`).
- Déclencheurs de lecture réseau : ouverture du dock (anti-rebond 60 s), connexion à la base, ⟳. **Aucune lecture au démarrage de QGIS** : le fournisseur se charge depuis la copie locale. La relecture « à l'ouverture d'un projet QGIS » (§ 8.2) ne sert qu'au groupe Projet QGIS : lot 4.
- Actions de ligne au lot 2 : Exécuter, Voir le code, Détails. « Ouvrir dans le modeleur / l'éditeur de scripts » (§ 8.2) est reporté au lot 4 : ouvrir la copie vérifiée dans un éditeur permettrait de la modifier, et les API de ces éditeurs sont internes au plugin Processing.
- Périmètre du lot : catalogue HTTP **seul**. Rien de la base (lots 4-5), pas de confiance par version au-delà de « catalogue de confiance d'office si l'empreinte concorde », pas de Check-in ni d'aide à la migration `script:` → `constructel:` (lot 6), pas de symboles/SVG (lot 7).
- Un script n'est **jamais importé** tant que l'empreinte de sa copie locale n'a pas été recalculée et trouvée égale à celle de `metadata.ini` ; un zip non conforme n'est pas extrait.
- URL du catalogue : `CONSTRUCTEL_RESOURCE_REPO_URL`, défaut `http://192.168.160.31:9080/` — **la même constante que `bridge_onboarding.RESOURCE_SHARING_REPO_URL`** (le serveur Docker sert `resource-repo/` à la racine du port 9080 ; l'URL `:8080/resource-repo/` de la spec § 5 et du README date de l'ancien nginx). `metadata.ini` et `collections/<id>.zip` sous cette base.
- Réseau : hors du fil de l'interface (`QgsTask.fromFunction`), opener **sans proxy** de `bridge_diagnostic` (`_DIRECT_OPENER`), échéance globale (`_Deadline`) : `metadata.ini` 5 s, chaque zip 30 s ; tailles plafonnées (`metadata.ini` 1 Mio, zip 20 Mio).
- Copie locale : `<profil>/constructel_bridge/resources/catalogue/<id>/<sha256[:16]>/…` (A2) (arborescence du zip conservée), index `…/catalogue/index.json` de la dernière lecture réussie. `<profil>` = `QgsApplication.qgisSettingsDirPath()`.
- Identifiants d'algorithme : `constructel:<name()>` (id du fournisseur `constructel`, `name()` de l'algorithme tel que défini par le script ou le modèle, ex. `constructel:geocode_asbuilt_depth`) — même suffixe que `script:<name()>` de Resource Sharing, ce que le lot 6 exploitera.
- Filtre `projets=` : dock **et** fournisseur (A1) ; ignoré sans identité (pas de session nominative connectée, ou registre des projets métier illisible).
- Version **2.3.0** (metadata.txt + changelog ASCII sur une ligne). Pas de `release.py` : publication sur GO de Simon.
- Vérifications : `python3 -m pytest -q` à la racine du worktree (1735 passed, 1 skipped sur `origin/main` 7bd48d0) et `QT_QPA_PLATFORM=offscreen python3 plugin-repo/packages/constructel_bridge_tests/smoke_real_qt.py` → `SMOKE OK`. Pas de Docker.
- Commits terminés par `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Empreinte : règles exactes (ce que le README laisse implicite)

Le Bridge recalcule l'empreinte sur le **contenu du zip téléchargé**, à l'identique de `package_collection.content_sha256` :

1. Fichiers = toutes les entrées `ZipInfo` dont `is_dir()` est faux. Les **entrées de répertoire** (nom finissant par `/`) sont exclues : elles n'existent pas dans les listes autorisées du lot 1.
2. Chemin = `ZipInfo.filename` **tel que décodé par `zipfile`** (UTF-8 si le drapeau 0x800 est posé, cp437 sinon), **sans normalisation Unicode** (ni NFC ni NFD), sans changement de casse, sans retrait de `./`. Un nom décodé différemment de celui du dépôt donne une autre empreinte : la collection est refusée, ce qui est le comportement voulu.
3. Tri = `sorted()` Python sur `str` (ordre des points de code, **sensible à la casse** : `"README.txt" < "Z.txt" < "a.txt" < "processing/x.py"`).
4. Pour chaque fichier : `chemin.encode("utf-8") + b"\0" + str(taille).encode("ascii") + b"\0"` puis les octets **décompressés** ; taille = `len(octets)`.
5. Empreinte = `hexdigest()` minuscule, comparée par égalité de chaînes à `sha256=` de `metadata.ini`.
6. Un zip contenant deux entrées de même nom est refusé avant tout calcul (`duplicate_entry`).

Copie locale : même calcul sur l'arborescence extraite (chemins POSIX relatifs), **en ignorant tout chemin dont une composante est `__pycache__`** ; l'extraction refuse ces entrées et le chargement des scripts se fait avec `sys.dont_write_bytecode = True`.

Conformité : un test compare le résultat du Bridge à `sha256=` du `metadata.ini` **réel** du dépôt pour chaque collection Processing (Task 1).

## Review Focus

1. **Nom de section ou empreinte piégés dans `metadata.ini`** (`[../../python]`, `[a/b]`, `sha256=` majuscule, tronquée ou absente) : la collection est écartée avant toute construction de chemin, les autres restent lues. Test : `test_parse_metadata_ecarte_id_et_empreinte_invalides` (Task 1).
2. **Zip piégé** (entrée `../../python/startup.py`, chemin absolu, `C:\…`, antislash, `__pycache__/`, taille décompressée énorme, plus de 500 entrées) : refusé, rien n'est écrit hors de `.staging/` et le dossier de staging est nettoyé. Tests : `test_extraction_refuse_chemins_dangereux`, `test_extraction_refuse_zip_trop_gros` (Task 2).
3. **Copie locale modifiée après extraction** (fichier édité à la main, antivirus qui tronque) : le script n'est pas importé au démarrage suivant, la ligne dit « copie locale modifiée », la lecture suivante la retélécharge. Tests : `test_copie_alteree_jamais_importee` (Task 4), `test_sync_retelecharge_copie_alteree` (Task 3).
4. **Serveur qui sert un zip non conforme** (fichier ajouté hors liste autorisée, zip reconstruit à moitié) : version précédente vérifiée conservée et signalée ; premier téléchargement → indisponible, jamais chargé. Tests : `test_sync_empreinte_non_conforme_garde_version_precedente`, `test_sync_empreinte_non_conforme_sans_copie_indisponible` (Task 3).
5. **Index absent, tronqué ou d'un autre format** (QGIS tué pendant l'écriture, premier lancement hors réseau) : aucune exception au démarrage, fournisseur vide, dock « Catalogue jamais lu », aucune boîte. Tests : `test_index_corrompu_rend_none` (Task 2), `test_install_sans_index_ni_reseau_sans_erreur` (Task 7).

---

### Task 1 : empreinte de contenu et lecture de `metadata.ini`

**Files :**
- Create : `plugin-repo/packages/constructel_bridge/bridge_resources_catalog.py`
- Test : `plugin-repo/packages/constructel_bridge_tests/test_bridge23_resources_catalog.py`

**Interfaces :**
- Produces :
  - `CATALOGUE_URL: str` (env `CONSTRUCTEL_RESOURCE_REPO_URL`, défaut `"http://192.168.160.31:9080/"`, toujours terminée par `/`)
  - `@dataclass(frozen=True) class CatalogueEntry: id: str; name: str; version: str; sha256: str; projets: tuple[str, ...]; description: str`
  - `parse_metadata(text: str) -> tuple[list[CatalogueEntry], list[tuple[str, str]]]` : entrées dans l'ordre de `[general] collections`, puis `(id, raison)` écartés (`"unsafe_id"`, `"bad_sha"`, `"missing_section"`). Seules les sections portant `sha256=` sont des collections pour le Bridge ; les autres (SVG, styles) sont ignorées sans être écartées. `ConfigParser(interpolation=None)`. `version` absente → `""`.
  - `SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")` (fullmatch), `SHA_RE = re.compile(r"[0-9a-f]{64}")`
  - `zip_content_sha256(archive: zipfile.ZipFile) -> str` (règles 1-6 ci-dessus ; lève `CatalogueError("duplicate_entry")`)
  - `tree_content_sha256(root: Path) -> str` (règle copie locale)
  - `class CatalogueError(Exception)` avec attribut `code: str`

- [ ] **Step 1 : écrire les tests qui échouent.** Chargement de `resource-repo/package_collection.py` par `importlib.util.spec_from_file_location` (racine = `Path(__file__).resolve().parents[3]`), comme `resource-repo/tests/test_catalogue_format.py`.

```python
def test_empreinte_bridge_conforme_metadata_ini_reel():
    # pour chaque collection de metadata.ini portant sha256= : zip en mémoire des
    # fichiers de pc.ALLOWLISTS[name], puis la même liste AVEC entrées de répertoire
    # ("processing/", "style/") comme en produirait un autre zippeur
    for name, expected in sections_with_sha():
        assert cat.zip_content_sha256(zip_of(name)) == expected
        assert cat.zip_content_sha256(zip_of(name, with_dirs=True)) == expected
    assert {n for n, _ in sections_with_sha()} == {"asbuilt_depth_geocoder", "layers_to_atlas", "merge_gpkg_by_jms"}

def test_empreinte_egale_package_collection_casse_et_unicode(tmp_path):
    names = ["b.txt", "B.txt", "Z/x.txt", "a/é.txt", "a/e\u0301.txt"]  # NFC et NFD distincts
    # fichiers écrits dans tmp_path, zip construit avec les mêmes noms
    assert cat.zip_content_sha256(archive) == pc.content_sha256(tmp_path, names)
    assert sorted(names)[0] == "B.txt"           # tri par point de code
    # renommer "a/e\u0301.txt" en NFC (dans un second zip) change l'empreinte

def test_empreinte_zip_refuse_doublon():
    # deux writestr("processing/a.py", ...) (UserWarning attendu) -> CatalogueError code "duplicate_entry"

def test_empreinte_arborescence_ignore_pycache(tmp_path):
    # extraction d'un zip connu dans tmp_path + processing/__pycache__/x.pyc
    assert cat.tree_content_sha256(tmp_path) == cat.zip_content_sha256(archive)

def test_parse_metadata_lit_les_collections_processing():
    entries, rejected = cat.parse_metadata(REAL_METADATA_TEXT)
    assert [e.id for e in entries] == ["merge_gpkg_by_jms", "asbuilt_depth_geocoder", "layers_to_atlas"]
    geo = entries[1]
    assert geo.version == "1.5.0" and geo.projets == ("GOFIBER",) and len(geo.sha256) == 64
    assert rejected == []

def test_parse_metadata_ecarte_id_et_empreinte_invalides():
    text = ("[general]\ncollections=../../python,a/b,MAJ,court,ok\n"
            "[../../python]\nname=x\nsha256=" + "0"*64 + "\n[a/b]\nname=x\nsha256=" + "0"*64 + "\n"
            "[MAJ]\nname=x\nsha256=" + "A"*64 + "\n[court]\nname=x\nsha256=abc\n[ok]\nname=Ok\nsha256=" + "1"*64 + "\n")
    entries, rejected = cat.parse_metadata(text)
    assert [e.id for e in entries] == ["ok"]
    assert dict(rejected) == {"../../python": "unsafe_id", "a/b": "unsafe_id", "MAJ": "bad_sha", "court": "bad_sha"}

def test_url_catalogue_identique_a_resource_sharing(bp18):   # stubs qgis chargés
    from constructel_bridge import bridge_onboarding
    assert cat.CATALOGUE_URL == bridge_onboarding.RESOURCE_SHARING_REPO_URL
```

- [ ] **Step 2 : lancer** `python3 -m pytest -q plugin-repo/packages/constructel_bridge_tests/test_bridge23_resources_catalog.py` → FAIL (`ModuleNotFoundError: constructel_bridge.bridge_resources_catalog`).
- [ ] **Step 3 : implémenter** les interfaces ci-dessus dans `bridge_resources_catalog.py` (aucun import `qgis`/Qt ; docstring de module qui recopie les règles 1-6).
- [ ] **Step 4 : relancer** la même commande → PASS ; puis `python3 -m pytest -q` → tout vert.
- [ ] **Step 5 : commit** `feat(bridge): empreinte de contenu du catalogue recalculée comme package_collection (ressources lot 2)`.

---

### Task 2 : extraction sûre, index et purge de la copie locale

**Files :**
- Modify : `plugin-repo/packages/constructel_bridge/bridge_resources_catalog.py`
- Test : `plugin-repo/packages/constructel_bridge_tests/test_bridge23_resources_catalog.py`

**Interfaces :**
- Consumes : `CatalogueEntry`, `zip_content_sha256`, `tree_content_sha256`, `CatalogueError` (Task 1).
- Produces :
  - `MAX_ZIP_BYTES = 20 * 1024 * 1024`, `MAX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024`, `MAX_ENTRIES = 500`
  - `catalogue_root(profile_dir: str) -> Path` → `<profile_dir>/constructel_bridge/resources/catalogue`
  - `safe_member_path(name: str) -> PurePosixPath | None` : `None` si vide, absolu, `..`, composante vide ou `.`, antislash, `:` (lecteur), NUL, ou composante `__pycache__`
  - `extract_verified(data: bytes, entry: CatalogueEntry, root: Path) -> Path` : ouvre le zip en mémoire, contrôle nombre d'entrées, somme des `file_size`, chemins (`safe_member_path`), doublons, **puis l'empreinte**, et seulement alors extrait dans `root/.staging/<id>-<sha[:12]>-<uuid4 hex>/` et renomme (`os.replace`) en `root/<id>/<sha256[:16]>/` (A2) ; rend ce chemin. Codes d'erreur : `"bad_zip"`, `"too_large"`, `"unsafe_path"`, `"duplicate_entry"`, `"hash_mismatch"`. Le staging est supprimé en cas d'échec ; une cible déjà présente est remplacée seulement si elle ne vérifie pas.
  - `verified_copy(root: Path, entry_id: str, sha: str) -> Path | None` : `root/<id>/<sha>` si présent et `tree_content_sha256` égal à `sha`
  - `@dataclass(frozen=True) class IndexEntry: entry: CatalogueEntry; state: str; reason: str; local_sha: str | None; local_version: str` (`local_version` = version de la copie `local_sha`, différente de `entry.version` quand une version précédente est conservée) — `state` ∈ `STATE_OK = "ok"`, `STATE_KEPT = "kept_previous"`, `STATE_UNAVAILABLE = "unavailable"` ; `reason` ∈ `""`, `"hash"`, `"download"`, `"unsafe"`, `"too_large"`, `"altered"`, `"load_error"` (ce dernier posé par le fournisseur, jamais écrit dans l'index)
  - `@dataclass(frozen=True) class CatalogueIndex: read_at: str; source_url: str; entries: tuple[IndexEntry, ...]` (`read_at` ISO 8601 avec fuseau)
  - `read_index(root: Path) -> CatalogueIndex | None` : `None` si absent, JSON invalide, `format != 1`, ou entrée invalide (id/sha relus par `SAFE_ID`/`SHA_RE`) ; ne lève jamais
  - `write_index(root: Path, index: CatalogueIndex) -> None` : JSON `{"format": 1, "read_at", "source_url", "collections": [{id, name, version, sha256, projets, description, state, reason, local_sha, local_version}]}`, écrit dans `index.json.tmp` puis `os.replace`
  - `purge(root: Path, keep: dict[str, str]) -> None` : supprime `root/<id>/<sha>` hors `keep` et les `root/<id>` absents de `keep` ; ne touche ni `index.json` ni rien hors de `root` ; vide `.staging/` ; erreurs de suppression ignorées (fichier verrouillé sous Windows : repris à la purge suivante)

- [ ] **Step 1 : écrire les tests qui échouent.**

```python
@pytest.mark.parametrize("name", ["../x.py", "/etc/x", "a/../../x", "C:/x", "a\\b.py", "a//b", "./a", "p/__pycache__/x.pyc", ""])
def test_safe_member_path_refuse(name):
    assert cat.safe_member_path(name) is None

def test_extraction_verifiee_pose_l_arborescence(tmp_path):
    path = cat.extract_verified(zip_bytes, entry, tmp_path)
    assert path == tmp_path / entry.id / entry.sha256
    assert (path / "processing/a.py").read_bytes() == b"x = 1\n" and (path / "svg/logo.svg").exists()
    assert list((tmp_path / ".staging").iterdir()) == []

def test_extraction_refuse_chemins_dangereux(tmp_path):
    # zip avec "../../evil.py" (empreinte calculée pour correspondre) -> code "unsafe_path"
    assert not (tmp_path.parent / "evil.py").exists() and not (tmp_path / entry.id).exists()

def test_extraction_refuse_empreinte_non_conforme(tmp_path):
    # entry.sha256 = "0"*64 -> code "hash_mismatch", aucun fichier sous tmp_path/entry.id

def test_extraction_refuse_zip_trop_gros(tmp_path, monkeypatch):
    monkeypatch.setattr(cat, "MAX_UNCOMPRESSED_BYTES", 10)   # -> "too_large"
    monkeypatch.setattr(cat, "MAX_ENTRIES", 1)                # zip à 2 fichiers -> "too_large"
    # data = b"pas un zip" -> "bad_zip"

def test_index_aller_retour(tmp_path):
    cat.write_index(tmp_path, index)
    assert cat.read_index(tmp_path) == index and not (tmp_path / "index.json.tmp").exists()

@pytest.mark.parametrize("content", ["", "{", "[]", '{"format": 2, "collections": []}',
                                     '{"format": 1, "read_at": "x", "source_url": "u", "collections": [{"id": "../x"}]}'])
def test_index_corrompu_rend_none(tmp_path, content):
    (tmp_path / "index.json").write_text(content)
    assert cat.read_index(tmp_path) is None

def test_purge_garde_les_versions_indexees(tmp_path):
    # tmp_path/a/<sha1>, a/<sha2>, b/<sha3>, .staging/x, index.json
    cat.purge(tmp_path, {"a": sha2})
    assert sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.glob("*/*")) == [f"a/{sha2}"]
    assert (tmp_path / "index.json").exists()
```

- [ ] **Step 2 : lancer** le fichier de test → FAIL (`AttributeError` sur les nouvelles fonctions).
- [ ] **Step 3 : implémenter** les interfaces (extraction : lecture via `archive.read(info)`, écriture binaire, jamais `extractall`).
- [ ] **Step 4 : relancer** → PASS ; `python3 -m pytest -q` → vert.
- [ ] **Step 5 : commit** `feat(bridge): copie locale du catalogue verifiee avant extraction, index et purge (ressources lot 2)`.

---

### Task 3 : synchronisation du catalogue (sans Qt, `fetch` injecté)

**Files :**
- Modify : `plugin-repo/packages/constructel_bridge/bridge_diagnostic.py` (extraction d'un `fetch_bytes` public ; `_read_url` le réutilise)
- Modify : `plugin-repo/packages/constructel_bridge/bridge_resources_catalog.py`
- Test : `plugin-repo/packages/constructel_bridge_tests/test_bridge23_resources_sync.py`

**Interfaces :**
- Consumes : Tasks 1-2.
- Produces :
  - `bridge_diagnostic.fetch_bytes(url: str, timeout: float, max_bytes: int) -> bytes` : opener sans proxy, échéance globale (`_Deadline` + `_call_before`), lève `ValueError("too_large")` dès que le corps dépasse `max_bytes` ; `_read_url` devient `fetch_bytes(...).decode("utf-8", errors="replace")` (tests du diagnostic inchangés)
  - `METADATA_TIMEOUT = 5.0`, `ZIP_TIMEOUT = 30.0`, `MAX_METADATA_BYTES = 1024 * 1024`
  - `@dataclass(frozen=True) class SyncResult: index: CatalogueIndex | None; offline: bool; error: str; keep: dict[str, str]`
  - `sync_catalogue(root: Path, base_url: str, fetch: Callable[[str, float, int], bytes], previous: CatalogueIndex | None, now: str, is_cancelled: Callable[[], bool] = lambda: False) -> SyncResult`
    - `metadata.ini` illisible (exception de `fetch`, décodage UTF-8 impossible, `[general]` absent) → `SyncResult(previous, offline=True, error=<texte>, keep=<local_sha de previous>)`, aucune écriture ;
    - pour chaque entrée, dans l'ordre : `verified_copy(root, id, sha)` présent → `ok` sans téléchargement ; sinon, dossier présent mais non vérifié → supprimé puis téléchargement de `base_url + "collections/" + id + ".zip"` et `extract_verified` ;
    - échec (`CatalogueError` ou exception réseau) → si `previous` a une copie vérifiée de cette collection (`verified_copy(root, id, prev.local_sha)`) : `kept_previous` avec `local_sha` et `local_version` de l'ancienne, sinon `unavailable` (`local_sha=None`) ; raison `hash` (`hash_mismatch`), `unsafe` (`unsafe_path`, `duplicate_entry`, `bad_zip`), `too_large`, sinon `download` ;
    - collections disparues de `metadata.ini` : absentes du nouvel index ;
    - `is_cancelled()` vrai entre deux collections → rend `previous` sans écrire (`offline=False`, `error="cancelled"`) ;
    - sinon `write_index` avec `read_at=now`, `source_url=base_url`, et `keep = {id: local_sha}` des entrées qui en ont une. La purge n'est **pas** faite ici (Task 7, après rafraîchissement du fournisseur).

- [ ] **Step 1 : écrire les tests qui échouent** (un faux `fetch` à dictionnaire `url -> bytes | Exception`, qui enregistre les URL demandées).

```python
def test_fetch_bytes_coupe_au_dela_du_plafond(monkeypatch):
    # _DIRECT_OPENER.open remplacé par une réponse de 10 octets ; max_bytes=4 -> ValueError("too_large")

def test_sync_premiere_lecture_extrait_et_indexe(tmp_path):
    result = cat.sync_catalogue(tmp_path, BASE, fetch, None, NOW)
    assert not result.offline and [e.state for e in result.index.entries] == ["ok", "ok"]
    assert cat.read_index(tmp_path) == result.index and result.keep == {"a": SHA_A, "b": SHA_B}

def test_sync_sans_changement_ne_retelecharge_pas(tmp_path):
    # seconde sync : seules les URL demandées sont [BASE + "metadata.ini"]

def test_sync_hors_connexion_garde_l_index(tmp_path):
    # fetch lève URLError sur metadata.ini
    assert result.offline and result.index == previous and result.keep == {"a": SHA_A}
    assert cat.read_index(tmp_path) == previous           # fichier non réécrit

def test_sync_empreinte_non_conforme_garde_version_precedente(tmp_path):
    # metadata annonce SHA_A2, le zip servi a un fichier de plus
    entry = result.index.entries[0]
    assert (entry.state, entry.reason, entry.local_sha, entry.local_version) == ("kept_previous", "hash", SHA_A, "1.0.0")
    assert entry.entry.sha256 == SHA_A2 and not (tmp_path / "a" / SHA_A2).exists()

def test_sync_empreinte_non_conforme_sans_copie_indisponible(tmp_path):
    assert (entry.state, entry.reason, entry.local_sha) == ("unavailable", "hash", None)

def test_sync_zip_injoignable_raison_download(tmp_path):
    # fetch lève socket.timeout sur le zip -> reason "download"

def test_sync_retelecharge_copie_alteree(tmp_path):
    # après une 1re sync, (tmp_path/"a"/SHA_A/"processing/a.py") modifié ; 2e sync -> zip redemandé, état ok, contenu d'origine

def test_sync_collection_retiree_disparait(tmp_path):
    # metadata sans "b" -> index sans "b", keep sans "b"

def test_sync_annulee_n_ecrit_rien(tmp_path):
    result = cat.sync_catalogue(tmp_path, BASE, fetch, previous, NOW, is_cancelled=lambda: True)
    assert result.error == "cancelled" and result.index == previous
```

- [ ] **Step 2 : lancer** `python3 -m pytest -q plugin-repo/packages/constructel_bridge_tests/test_bridge23_resources_sync.py plugin-repo/packages/constructel_bridge_tests/test_bridge19_diagnostic.py` → FAIL sur les nouveaux tests seulement.
- [ ] **Step 3 : implémenter** `fetch_bytes` puis `sync_catalogue`.
- [ ] **Step 4 : relancer** → PASS ; `python3 -m pytest -q` → vert.
- [ ] **Step 5 : commit** `feat(bridge): synchronisation du catalogue Constructel, hors connexion sur la derniere copie (ressources lot 2)`.

---

### Task 4 : fournisseur Processing « Constructel »

**Files :**
- Create : `plugin-repo/packages/constructel_bridge/bridge_resources_provider.py`
- Modify : `plugin-repo/packages/constructel_bridge/bridge_resources_catalog.py` (planification pure)
- Modify : `plugin-repo/packages/constructel_bridge_tests/stubs/qgis/core.py` (`QgsProcessingProvider`, `QgsProcessingAlgorithm`, `QgsProcessingModelAlgorithm`, `QgsApplication.processingRegistry()`)
- Test : `plugin-repo/packages/constructel_bridge_tests/test_bridge23_resources_provider.py`

**Interfaces :**
- Consumes : `CatalogueIndex`, `IndexEntry`, `verified_copy`, `STATE_*` (Task 2).
- Produces :
  - `@dataclass(frozen=True) class LoadableCollection: entry: CatalogueEntry; path: Path; scripts: tuple[Path, ...]; models: tuple[Path, ...]` (dans `bridge_resources_catalog`)
  - `collection_sources(path: Path) -> tuple[tuple[Path, ...], tuple[Path, ...]]` : `processing/*.py` et `models/*.model3` **enfants directs**, triés ; le reste (README, style, svg) n'est pas chargé mais reste à côté
  - `plan_loading(index: CatalogueIndex | None, root: Path) -> tuple[list[LoadableCollection], dict[str, str]]` : collections dont `local_sha` vérifie (`verified_copy`), dans l'ordre de l'index ; second élément `{id: "altered"}` pour celles dont la copie ne vérifie plus
  - `PROVIDER_ID = "constructel"` ; `class ConstructelProvider(QgsProcessingProvider)` : `id()` → `"constructel"`, `name()` → `"Constructel"`, `longName()` → `"Constructel Bridge"`, `icon()` → icône du plugin ; `set_plan(plan: list[LoadableCollection]) -> None` ; `loadAlgorithms()` charge le plan ; `load_report() -> dict[str, CollectionLoad]`
  - `@dataclass(frozen=True) class CollectionLoad: algorithm_ids: tuple[str, ...]; display_names: tuple[str, ...]; errors: tuple[str, ...]`
  - `load_script_algorithms(path: Path, module_name: str) -> list` : `importlib.util.spec_from_file_location` + `exec_module` sous `sys.dont_write_bytecode = True` (restauré dans `finally`), module inscrit dans `sys.modules` sous `module_name = "constructel_bridge_catalogue_<id>_<sha[:12]>_<stem>"` ; rend une instance de chaque classe de l'espace du module telle que `issubclass(cls, QgsProcessingAlgorithm)`, `cls.__module__ == module_name` et `cls is not QgsProcessingAlgorithm` (les classes des scripts actuels sont définies sous un `if`, au niveau du module)
  - Chargement d'un modèle : `QgsProcessingModelAlgorithm()` puis `fromFile(str(path))` ; échec → erreur
  - Une exception (`Exception` ou `SystemExit`) à l'import d'un script, ou un `addAlgorithm` refusé (nom déjà pris par une collection précédente), devient une entrée de `errors` et une ligne de `QgsMessageLog` (onglet « Constructel Bridge ») ; les autres scripts et collections continuent

- [ ] **Step 1 : étendre les stubs puis écrire les tests qui échouent.** Stubs : `QgsProcessingProvider` (liste `_algs`, `addAlgorithm(alg)` rend `False` si `alg.name()` déjà présent, `refreshAlgorithms()` vide puis appelle `loadAlgorithms()`, `algorithms()`), `QgsProcessingAlgorithm` (base vide), `QgsProcessingModelAlgorithm.fromFile(path)` (lit un JSON `{"name": …}` de test, rend `False` sinon), registre (`addProvider`, `removeProvider`, `providerById`, `algorithmById` sur `"<provider>:<name>"`). Fixture : collection écrite dans `tmp_path` puis indexée via `extract_verified`.

```python
SCRIPT = '''
import pathlib
pathlib.Path(__file__).with_name("IMPORTED").write_text("1")
from qgis.core import QgsProcessingAlgorithm
if True:
    class A(QgsProcessingAlgorithm):
        def name(self): return "layers_to_atlas"
        def displayName(self): return "Layers to Atlas"
        def createInstance(self): return A()
'''

def test_fournisseur_charge_script_et_modele_sous_constructel(prov, tmp_path):
    provider = prov.ConstructelProvider(); provider.set_plan(plan); provider.refreshAlgorithms()
    assert sorted(a.name() for a in provider.algorithms()) == ["controle_profondeurs", "layers_to_atlas"]
    assert provider.id() == "constructel"
    assert provider.load_report()["atlas"].algorithm_ids == ("constructel:layers_to_atlas",)

def test_copie_alteree_jamais_importee(prov, tmp_path):
    (copy / "processing/a.py").write_text(SCRIPT + "\n# modifie")
    plan, altered = cat.plan_loading(index, tmp_path)
    assert plan == [] and altered == {"atlas": "altered"}
    assert not (copy / "processing/IMPORTED").exists()

def test_script_qui_plante_isole(prov, tmp_path):
    # collection 1 : script "raise RuntimeError('boum')" ; collection 2 : SCRIPT
    assert "boum" in report["c1"].errors[0] and report["c2"].algorithm_ids == ("constructel:layers_to_atlas",)

def test_script_qui_appelle_sys_exit_isole(prov, tmp_path):
    # "import sys; sys.exit(3)" -> erreur, QGIS non arrêté (pas de SystemExit propagée)

def test_nom_d_algorithme_en_double_garde_le_premier(prov, tmp_path):
    # deux collections définissent name() == "x" -> la 1re garde l'algorithme, la 2e a une erreur

def test_pas_de_pycache_dans_la_copie(prov, tmp_path):
    assert not list(copy.rglob("__pycache__"))

def test_collection_sources_enfants_directs(tmp_path):
    # processing/a.py, processing/sub/b.py, models/m.model3, style/s.qml
    assert cat.collection_sources(tmp_path) == ((tmp_path / "processing/a.py",), (tmp_path / "models/m.model3",))
```

- [ ] **Step 2 : lancer** `python3 -m pytest -q plugin-repo/packages/constructel_bridge_tests/test_bridge23_resources_provider.py` → FAIL.
- [ ] **Step 3 : implémenter** `collection_sources`, `plan_loading` puis le fournisseur. Garder une référence Python forte au fournisseur côté contrôleur (Task 7) : un `QgsProcessingProvider` Python collecté pendant que QGIS le tient fait planter QGIS.
- [ ] **Step 4 : relancer** → PASS ; `python3 -m pytest -q` → vert.
- [ ] **Step 5 : commit** `feat(bridge): fournisseur Processing Constructel, scripts importes seulement si la copie verifie (ressources lot 2)`.

---

### Task 5 : modèle du dock (groupes, lignes, états, doublons, filtre `projets=`)

**Files :**
- Create : `plugin-repo/packages/constructel_bridge/bridge_resources_model.py`
- Test : `plugin-repo/packages/constructel_bridge_tests/test_bridge23_resources_model.py`

**Interfaces :**
- Consumes : `CatalogueIndex`, `IndexEntry`, `STATE_*` (Task 2) ; `CollectionLoad` (Task 4, passé comme simple données : `dict[str, CollectionLoad]`).
- Produces :
  - `GROUP_ORDER = ("catalogue", "qgis_project", "projet", "shared", "mine")` (ordre § 8.2 ; seul `"catalogue"` est rempli au lot 2)
  - `@dataclass(frozen=True) class ResourceRow: key: str; kind: str; name: str; detail: str; state: str; reason: str; kept_version: str; duplicate_of: tuple[str, ...]; algorithm_ids: tuple[str, ...]; algorithm_names: tuple[str, ...]; description: str; source_id: str; sha256: str; path: str` — `key` unique toutes sources confondues (`"catalogue:<id>"`), `kind` ∈ `"script"`, `"model"`, `"mixed"`, `detail` = version pour le catalogue, `path` = copie locale chargée (`""` si aucune)
  - `@dataclass(frozen=True) class DockGroup: key: str; title_param: str; rows: tuple[ResourceRow, ...]`
  - `@dataclass(frozen=True) class GroupInput: key: str; title_param: str; rows: tuple[ResourceRow, ...]` (une par groupe ; `key` dans `GROUP_ORDER`, plusieurs `"projet"` admis, un par projet métier)
  - `build_groups(inputs: Sequence[GroupInput]) -> list[DockGroup]` : tri stable par `GROUP_ORDER.index(key)`, une ligne déjà vue (même `key`) est retirée des groupes suivants, groupe vide retiré
  - `visible_for(entry: CatalogueEntry, projet_codes: frozenset[str] | None) -> bool` : `True` si `projet_codes is None` ou `entry.projets` vide ou intersection non vide
  - `catalogue_rows(index: CatalogueIndex | None, root: str, loads: dict[str, CollectionLoad], altered: dict[str, str], registry_ids: frozenset[str], projet_codes: frozenset[str] | None) -> GroupInput` : une ligne par collection visible ; `path` = `root/<id>/<local_sha>` si `local_sha` ; état final : `altered` → `unavailable/altered` ; erreurs de chargement sans aucun algorithme → `unavailable/load_error` ; sinon état et raison de l'index ; `kept_version` = `local_version` quand `state == "kept_previous"`, `""` sinon ; `duplicate_of` = `"script:<name>"` présents dans `registry_ids` pour chaque nom d'algorithme chargé
  - `filter_rows(groups: list[DockGroup], text: str) -> list[DockGroup]` : `casefold()` sur nom, description et noms d'algorithme ; groupes vidés retirés
  - `status(index: CatalogueIndex | None, syncing: bool, offline: bool) -> tuple[str, dict]` : `("res.status_syncing", {})` si `syncing` ; `("res.status_never", {})` si `index is None` ; `("res.status_offline", {"date": d})` si `offline` ; sinon `("res.status_read", {"date": d})`, `d = format_copy_date(index.read_at)`
  - `format_copy_date(iso: str) -> str` : `"01/12 14:32"` (heure locale de l'horodatage), `iso` illisible → `iso`
  - `missing_algorithms(child_ids: Iterable[str], available_ids: frozenset[str]) -> list[str]` (triés, sans doublon)

- [ ] **Step 1 : écrire les tests qui échouent.**

```python
def test_groupes_dans_l_ordre_de_la_spec_et_vides_masques():
    groups = rm.build_groups([gi("mine", [row("x")]), gi("catalogue", [row("a")]), gi("shared", [])])
    assert [g.key for g in groups] == ["catalogue", "mine"]

def test_ligne_visible_a_plusieurs_titres_seulement_dans_le_premier_groupe():
    groups = rm.build_groups([gi("shared", [row("k")]), gi("projet", [row("k")], "GOFIBER")])
    assert [(g.key, [r.key for r in g.rows]) for g in groups] == [("projet", ["k"])]

@pytest.mark.parametrize("codes, visible", [(None, True), (frozenset(), False), (frozenset({"GOFIBER"}), True), (frozenset({"ORFEO"}), False)])
def test_filtre_projets_affichage_seul_ignore_sans_identite(codes, visible):
    assert rm.visible_for(entry(projets=("GOFIBER",)), codes) is visible
    assert rm.visible_for(entry(projets=()), codes) is True

def test_ligne_catalogue_etats():
    # index : a ok, b kept_previous/hash, c unavailable/download ; altered {"d": "altered"} ; loads e sans algo et avec erreur
    assert states == {"a": ("ok", ""), "b": ("kept_previous", "hash"), "c": ("unavailable", "download"),
                      "d": ("unavailable", "altered"), "e": ("unavailable", "load_error")}

def test_doublon_resource_sharing_signale():
    row = only_row(rm.catalogue_rows(..., registry_ids=frozenset({"script:layers_to_atlas", "native:buffer"}), ...))
    assert row.duplicate_of == ("script:layers_to_atlas",)

def test_recherche_insensible_a_la_casse_et_par_nom_d_algorithme():
    assert keys(rm.filter_rows(groups, "ATLAS")) == ["catalogue:layers_to_atlas"]
    assert keys(rm.filter_rows(groups, "geocode_asbuilt")) == ["catalogue:asbuilt_depth_geocoder"]
    assert rm.filter_rows(groups, "zzz") == []

def test_ligne_d_etat():
    assert rm.status(None, False, True) == ("res.status_never", {})
    assert rm.status(idx("2026-12-01T14:32:00+01:00"), False, True) == ("res.status_offline", {"date": "01/12 14:32"})
    assert rm.status(idx(...), True, False)[0] == "res.status_syncing"

def test_modele_qui_appelle_un_algorithme_absent():
    assert rm.missing_algorithms(["constructel:x", "native:buffer", "constructel:x"], frozenset({"native:buffer"})) == ["constructel:x"]
```

- [ ] **Step 2 : lancer** le fichier → FAIL.
- [ ] **Step 3 : implémenter** (aucun import `qgis`/Qt).
- [ ] **Step 4 : relancer** → PASS ; `python3 -m pytest -q` → vert.
- [ ] **Step 5 : commit** `feat(bridge): modele du dock Ressources, groupes ordonnes pour les lots suivants (ressources lot 2)`.

---

### Task 6 : dock « Ressources Constructel » et dialogue Détails (Qt)

**Files :**
- Create : `plugin-repo/packages/constructel_bridge/bridge_resources_dock.py`
- Modify : `plugin-repo/packages/constructel_bridge/i18n/translations.py` (clés `res.*`, FR/EN/PT)
- Modify : `plugin-repo/packages/constructel_bridge_tests/fakes_widgets.py` (`_Dock(_W)` : `setWidget/widget`, `setObjectName/objectName`, `setWindowTitle`, `visibilityChanged = _Sig()`, `toggleViewAction()` rendant un `_Action` ; `_PlainText(_W)` : `setPlainText/toPlainText`, `setReadOnly/isReadOnly`)
- Modify : `plugin-repo/packages/constructel_bridge_tests/smoke_real_qt.py`
- Test : `plugin-repo/packages/constructel_bridge_tests/test_bridge23_resources_dock.py`

**Interfaces :**
- Consumes : `DockGroup`, `ResourceRow`, `status`, `filter_rows` (Task 5) ; `home_style_sheet`, `set_role` ; `bridge_qgis_dialogs.fitted_size`.
- Produces :
  - `DOCK_OBJECT_NAME = "ConstructelBridgeResourcesDock"` (QGIS mémorise visibilité et position par ce nom)
  - `@dataclass(frozen=True) class DockView: groups: tuple[DockGroup, ...]; status_key: str; status_params: dict; syncing: bool; rs_available: bool`
  - `class ResourcesDock(QDockWidget)` : `__init__(parent, on_refresh: Callable[[], None], on_run: Callable[[ResourceRow, str], None], on_details: Callable[[ResourceRow], None])` ; `render(view: DockView) -> None` ; attributs lus par les tests : `_refresh` (QToolButton ⟳, désactivé pendant `syncing`), `_search` (QLineEdit, placeholder `tr("res.search")`), `_tree` (QTreeWidget, objectName `bridgeResourcesTree`, colonnes nom / détail / état, groupes en éléments de premier niveau dépliés, titre par `group_title(group)`), `_status` (QLabel rôle `muted`), `_empty` (QLabel `tr("res.empty_search")` visible seulement si la recherche vide tout)
  - Contenu du dock : `QWidget` objectName `bridgeResources`, `setStyleSheet(home_style_sheet(palette))` ; largeur minimale 260 px ; chaque ligne porte en dernière colonne (`setItemWidget`) un bouton ▶ (`tr("res.run")`, menu des algorithmes si plusieurs, désactivé si aucun algorithme chargé) et un bouton ⋯ (`tr("res.more")`, menu : `tr("res.view_code")`, `tr("res.details")`) ; doublon : icône `/mIconWarning.svg` et infobulle `duplicate_hint(row, rs_available)`
  - `group_title(group: DockGroup) -> str` : `"catalogue"` → `tr("res.group_catalogue")` (les autres clés de groupe arriveront au lot 4 ; une clé inconnue rend `group.title_param`)
  - `state_label(row: ResourceRow) -> str` : chaîne `if` d'appels littéraux — `ok` → `res.state_ok` ; `kept_previous/hash` → `res.state_kept_hash` ; `kept_previous/download` → `res.state_kept_download` ; `unavailable/hash` → `res.state_unavailable_hash` ; `unavailable/altered` → `res.state_unavailable_altered` ; `unavailable/load_error` → `res.state_load_error` ; `unavailable/download`, `unsafe`, `too_large` → `res.state_unavailable_download`
  - `duplicate_hint(row: ResourceRow, rs_available: bool) -> str` : `res.duplicate_help_rs` (Resource Sharing installé : Extensions › Resource Sharing › Installées › désinstaller la collection) ou `res.duplicate_help_folder` (QGIS 4 / sans Resource Sharing : retirer le fichier du dossier des scripts Processing du profil) ; les deux rappellent qu'un modèle qui appelle `script:{name}` devra appeler `constructel:{name}` et que le Bridge ne supprime rien
  - `class ResourceDetailsDialog(QDialog)` : `__init__(parent, row: ResourceRow)` ; objectName `bridgeHome` et feuille de style (via `bridge_qgis_dialogs.style_dialog(dialog, tr("res.details_title", name=row.name))`), taille `fitted_size(self, (860, 620))` ; formulaire (version, empreinte, source `tr("res.group_catalogue")`, copie locale, algorithmes), liste des fichiers de `row.path`, `QPlainTextEdit` **lecture seule** montrant le fichier choisi (`.py`, `.model3`, `.qml`, `.txt`, `.md`, `.json`, `.csv`, `.svg` en UTF-8 `errors="replace"`, 2 Mio affichés au plus ; autre extension → `tr("res.details_binary")`) ; premier `processing/*.py` ou `models/*.model3` sélectionné à l'ouverture ; `Voir le code` ouvre ce même dialogue (réutilisable par le dialogue de confiance du lot 4)
  - Clés i18n ajoutées (FR/EN/PT, mêmes variables) : `menu.resources`, `res.dock_title`, `res.refresh`, `res.search`, `res.empty_search`, `res.group_catalogue`, `res.status_read`, `res.status_offline`, `res.status_syncing`, `res.status_never`, `res.state_ok`, `res.state_kept_hash`, `res.state_kept_download`, `res.state_unavailable_hash`, `res.state_unavailable_download`, `res.state_unavailable_altered`, `res.state_load_error`, `res.duplicate`, `res.duplicate_help_rs`, `res.duplicate_help_folder`, `res.run`, `res.more`, `res.view_code`, `res.details`, `res.details_title`, `res.details_version`, `res.details_sha`, `res.details_source`, `res.details_copy`, `res.details_algorithms`, `res.details_files`, `res.details_binary`, `res.kind_script`, `res.kind_model`, `res.missing_algorithms`, `res.processing_unavailable`. Libellés FR de référence : « Ressources Constructel », « Relire le catalogue », « Rechercher… », « Catalogue Constructel », « Catalogue lu le {date} », « Hors connexion · copie du {date} », « Lecture du catalogue… », « Catalogue jamais lu : vérifiez l'accès au réseau Constructel puis relisez. », « À jour », « Mise à jour refusée (empreinte non conforme) : version {version} conservée », « Indisponible : copie locale modifiée, relisez le catalogue ».

- [ ] **Step 1 : écrire les tests qui échouent** (fixture comme `test_bridge21_dialogs.dlg` : `bp18`, doublures posées sur `QtWidgets` dont `QDockWidget=_Dock`, `QPlainTextEdit=_PlainText`, `QTreeWidget=_ItemTree`, `QTreeWidgetItem=_Item`, `QToolButton=_ToolButton`, `QMenu=_Menu`, module rechargé).

```python
def test_dock_nomme_et_style(dock):
    d = dock.ResourcesDock(None, *callbacks)
    assert d.objectName() == "ConstructelBridgeResourcesDock" and d.widget().objectName() == "bridgeResources"
    assert "background: #" not in d.widget().styleSheet()          # aucune couleur de fond en dur

def test_rendu_groupe_catalogue_et_ligne_d_etat(dock):
    d.render(view(groups=[catalogue_group(row_ok, row_kept)], status=("res.status_offline", {"date": "01/12 14:32"})))
    top = d._tree.topLevelItem(0)
    assert top.text(0) == dock.tr("res.group_catalogue") and top.childCount() == 2
    assert top.child(1).text(2) == dock.tr("res.state_kept_hash", version="1.4.0")
    assert d._status.text() == dock.tr("res.status_offline", date="01/12 14:32")

def test_refresh_desactive_pendant_la_lecture_et_rappel(dock):
    d.render(view(syncing=True)); assert not d._refresh.isEnabled()
    d.render(view(syncing=False)); d._refresh.clicked.emit(); assert calls == ["refresh"]

def test_executer_un_ou_plusieurs_algorithmes(dock):
    # ligne à 1 algorithme : clic ▶ -> on_run(row, "constructel:layers_to_atlas")
    # ligne à 2 algorithmes : ▶ porte un menu de 2 actions ; ligne sans algorithme : ▶ désactivé

def test_recherche_filtre_et_message_vide(dock):
    d._search.setText("zzz"); assert d._tree.topLevelItemCount() == 0 and d._empty.isVisible()

def test_doublon_infobulle_selon_resource_sharing(dock):
    assert "script:layers_to_atlas" in dock.duplicate_hint(row_dup, True) and "constructel:layers_to_atlas" in dock.duplicate_hint(row_dup, True)
    assert dock.duplicate_hint(row_dup, True) != dock.duplicate_hint(row_dup, False)

def test_details_lecture_seule_et_borne_1366x768(dock, tmp_path):
    dialog = dock.ResourceDetailsDialog(None, row_with_path(tmp_path))
    assert dialog._code.isReadOnly() and "class A" in dialog._code.toPlainText()
    assert dialog.objectName() == "bridgeHome" and dialog.size[0] <= 1366 and dialog.size[1] <= 768

def test_libelles_d_etat_litteraux():
    # ast : dans bridge_resources_dock.py, tout tr() a une clé littérale (comme test_no_dynamic_tr_key_in_20_modules)
```

- [ ] **Step 2 : lancer** `python3 -m pytest -q plugin-repo/packages/constructel_bridge_tests/test_bridge23_resources_dock.py` → FAIL.
- [ ] **Step 3 : implémenter** la vue et ajouter les clés dans les trois langues.
- [ ] **Step 4 : ajouter à `smoke_real_qt.py`** une fonction `smoke_resources()` appelée dans `main()` avant le `print("SMOKE OK", …)` : construit `ResourcesDock` avec de vrais widgets, `render` un groupe catalogue (ligne ok à 1 algorithme, ligne à 2 algorithmes, ligne indisponible, ligne en doublon), saisit une recherche puis l'efface, ouvre le menu ⋯ (`menu.actions()` non vide), construit `ResourceDetailsDialog` sur une copie écrite dans un `tempfile.TemporaryDirectory()`, l'affiche, `app.processEvents()`, change de fichier dans la liste, ferme ; `render` en `syncing=True` puis avec `groups=()` et `status_never`.
- [ ] **Step 5 : vérifier** `python3 -m pytest -q` → vert, puis `QT_QPA_PLATFORM=offscreen python3 plugin-repo/packages/constructel_bridge_tests/smoke_real_qt.py` → `SMOKE OK`.
- [ ] **Step 6 : commit** `feat(bridge): dock Ressources Constructel et dialogue Details en lecture seule (ressources lot 2)`.

---

### Task 7 : contrôleur et câblage dans `bridge_plugin.py`

**Files :**
- Create : `plugin-repo/packages/constructel_bridge/bridge_resources.py`
- Modify : `plugin-repo/packages/constructel_bridge/bridge_plugin.py` (`__init__`, `initGui`, `unload`, `_load_projet_registry`, `_reset_projet_registry`)
- Modify : `plugin-repo/packages/constructel_bridge_tests/stubs/qgis/gui.py` / `core.py` si un appel manque (`iface.addDockWidget`, `removeDockWidget`, `addToolBarIcon`)
- Test : `plugin-repo/packages/constructel_bridge_tests/test_bridge23_resources_wiring.py`

**Interfaces :**
- Consumes : Tasks 2-6 ; `bridge_diagnostic.fetch_bytes` ; patron `_PENDING_TASKS` de `bridge_diagnostic_dialog.py` (référence forte sur la `QgsTask` jusqu'à `on_finished`).
- Produces :
  - `SHOWN_DEBOUNCE_S = 60.0`
  - `class ResourcesController` : `__init__(iface, profile_dir: str, icon, log: Callable[[str], None], clock: Callable[[], float] = time.monotonic, run_task: Callable | None = None)` (`run_task(fn, on_finished)` injecté par les tests ; défaut : `QgsTask.fromFunction` + `QgsApplication.taskManager().addTask`)
  - `install() -> QAction` : lit l'index (`read_index`), `plan_loading`, crée et enregistre le fournisseur (`processingRegistry().addProvider`), crée le dock caché, `iface.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)`, connecte `visibilityChanged` ; rend `dock.toggleViewAction()` avec l'icône `/processingAlgorithm.svg` et le texte `tr("menu.resources")`. **Aucun accès réseau.**
  - `request_sync(reason: str) -> bool` : `reason` ∈ `"refresh"`, `"connect"`, `"shown"` ; ignorée (rend `False`) si une lecture tourne, ou si `reason == "shown"` et une lecture a démarré il y a moins de `SHOWN_DEBOUNCE_S` ; sinon lance `sync_catalogue(root, CATALOGUE_URL, fetch_bytes, previous, now)` dans `run_task` et rend `True`
  - `_on_sync_done(result: SyncResult) -> None` (fil de l'interface) : `set_plan` + `refreshAlgorithms()`, **puis** `purge(root, result.keep)`, puis rendu ; une exception de la tâche est journalisée et rendue comme hors connexion, jamais une boîte
  - `set_identity(projet_codes: frozenset[str] | None) -> None` : re-rendu seul, sans réseau
  - `run(row: ResourceRow, algorithm_id: str) -> None` : modèle → `missing_algorithms(child ids, ids du registre)` non vide → `iface.messageBar().pushWarning` avec `tr("res.missing_algorithms", ids=…)` et rien n'est lancé ; sinon `processing.execAlgorithmDialog(algorithm_id)` (import local ; `ImportError` → `tr("res.processing_unavailable")`)
  - `details(row: ResourceRow) -> None` : ouvre `ResourceDetailsDialog`
  - `unload() -> None` : annule la tâche en cours (`task.cancel()`, le `is_cancelled` passé à `sync_catalogue` lit `task.isCanceled()`), `removeProvider`, `iface.removeDockWidget`, `dock.deleteLater()`
  - Dans `bridge_plugin.py` : `self._resources = None` dans `__init__` ; dans `initGui` après la barre d'outils, `ResourcesController(...).install()` sous `try/except Exception` journalisé (le Bridge démarre même si le lot échoue) ; l'action rendue est ajoutée au sous-menu Database « Constructel Bridge », au menu déroulant de la barre d'outils (après `action_load_project`) et comme icône propre (`iface.addToolBarIcon`) ; fin de `_load_projet_registry` : `set_identity(self._resources_identity())` puis `request_sync("connect")` ; `_reset_projet_registry` : `set_identity(None)` ; `unload` : `removeToolBarIcon`, `removePluginDatabaseMenu`, `self._resources.unload()`
  - `_resources_identity() -> frozenset[str] | None` : `frozenset(p.code for p in self._projets)` si `_is_nominative_session()` **et** `self._projet_caps.registry`, sinon `None`

- [ ] **Step 1 : écrire les tests qui échouent** (`bp18` pour le plugin ; contrôleur testé avec un `run_task` synchrone, un faux `iface`, `profile_dir=tmp_path`, et `fetch_bytes` remplacé par `monkeypatch`).

```python
def test_install_sans_index_ni_reseau_sans_erreur(ctl, tmp_path, monkeypatch):
    monkeypatch.setattr(diag, "fetch_bytes", boom)          # tout appel réseau échoue le test
    action = ctl.install()
    assert registry.providerById("constructel") is ctl._provider and ctl._provider.algorithms() == []
    assert ctl._dock._status.text() == tr("res.status_never") and fetched == []

def test_install_charge_la_copie_locale_hors_connexion(ctl, tmp_path):
    # index + copie vérifiée préparés -> algorithmes chargés sans aucun appel réseau

def test_lecture_puis_rafraichissement_puis_purge(ctl, tmp_path):
    # ancienne copie a/<SHA_A> indexée ; serveur annonce SHA_A2 conforme
    assert ctl.request_sync("refresh") is True
    assert order == ["refreshAlgorithms", "purge"] and not (root / "a" / SHA_A).exists()

def test_anti_rebond_a_l_ouverture_du_dock(ctl):
    assert ctl.request_sync("shown") is True
    clock.t += 30; assert ctl.request_sync("shown") is False
    assert ctl.request_sync("refresh") is True              # ⟳ n'est pas freiné
    clock.t += 61; assert ctl.request_sync("shown") is True

def test_une_seule_lecture_a_la_fois(ctl):
    # run_task qui ne termine pas -> second request_sync rend False

def test_modele_avec_algorithme_absent_message_clair(ctl):
    # modèle dont un enfant cite "constructel:absent" -> pushWarning, execAlgorithmDialog jamais appelé

def test_identite_none_en_login_partage_ou_registre_illisible(bp18):
    # _auth_mode partagé -> None ; nominatif + caps.registry False -> None ; nominatif + registre -> frozenset({"GOFIBER"})

def test_init_gui_et_unload_cablent_le_dock_et_le_fournisseur(bp18):
    plugin.initGui()
    assert tr("menu.resources") in menu_texts(plugin) and registry.providerById("constructel") is not None
    plugin.unload()
    assert registry.providerById("constructel") is None and removed_docks == [plugin._resources._dock]

def test_echec_du_lot_ne_bloque_pas_le_demarrage(bp18, monkeypatch):
    # ResourcesController.install lève -> initGui termine, message au journal, plugin._resources is None
```

- [ ] **Step 2 : lancer** `python3 -m pytest -q plugin-repo/packages/constructel_bridge_tests/test_bridge23_resources_wiring.py` → FAIL.
- [ ] **Step 3 : implémenter** le contrôleur puis le câblage.
- [ ] **Step 4 : étendre `smoke_resources()`** : construire `ResourcesController` avec un `run_task` synchrone et un faux `iface` (QMainWindow réel pour `addDockWidget`), `install()`, afficher le dock, `request_sync("refresh")` sur un faux `fetch` qui lève, vérifier le rendu hors connexion, `unload()`.
- [ ] **Step 5 : vérifier** `python3 -m pytest -q` → vert, puis la fumée → `SMOKE OK`.
- [ ] **Step 6 : commit** `feat(bridge): dock Ressources branche sur le menu, la barre d'outils et la connexion (ressources lot 2)`.

---

### Task 8 : revue i18n, version 2.3.0 et changelog

**Files :**
- Modify : `plugin-repo/packages/constructel_bridge/metadata.txt` (`version=2.3.0`, `changelog=v2.3.0 - …`, l'entrée 2.2.1 passe en retrait `    v2.2.1 - …`)
- Modify : `plugin-repo/packages/constructel_bridge_tests/test_bridge20_i18n.py` (`test_metadata_is_221` → `test_metadata_is_230`, ordre des entrées avec `v2.2.1` en retrait ; borne de `test_221_changelog_is_ascii_and_names_the_change` adaptée : l'entrée 2.2.1 finit avant `\n    v2.2.0 - `)
- Create : `plugin-repo/packages/constructel_bridge_tests/test_bridge23_i18n.py`

**Interfaces :**
- Consumes : clés `res.*` et `menu.resources` (Task 6), modules des Tasks 1-7.

- [ ] **Step 1 : écrire les tests qui échouent.**

```python
KEYS_23 = ["menu.resources", "res.dock_title", ...]          # liste exacte de la Task 6
MODULES_23 = ["bridge_resources.py", "bridge_resources_dock.py", "bridge_resources_provider.py"]

@pytest.mark.parametrize("key", KEYS_23)
def test_cles_23_dans_les_trois_langues_memes_variables(key): ...    # patron test_bridge20_i18n

@pytest.mark.parametrize("module", MODULES_23)
def test_aucune_cle_tr_dynamique(module): ...

def test_modules_purs_sans_qt_ni_qgis():
    for name in ("bridge_resources_catalog.py", "bridge_resources_model.py"):
        imports = imported_modules(PLUGIN_DIR / name)      # ast
        assert not any(m.startswith(("qgis", "PyQt")) for m in imports), name

def test_metadata_230_changelog_ascii():
    entry = meta[meta.index("changelog=v2.3.0 - "):meta.index("\n    v2.2.1 - ")]
    assert entry.isascii() and "\n" not in entry
    assert entry.startswith("changelog=v2.3.0 - feat(plugin): panneau Ressources Constructel")
    for word in ("Processing", "constructel:", "hors connexion", "sha256", "Resource Sharing", "projets=", "9080"):
        assert word in entry, word
```

- [ ] **Step 2 : lancer** `python3 -m pytest -q plugin-repo/packages/constructel_bridge_tests/test_bridge23_i18n.py plugin-repo/packages/constructel_bridge_tests/test_bridge20_i18n.py` → FAIL (version 2.2.1).
- [ ] **Step 3 : écrire l'entrée de changelog** (ASCII, une ligne, numérotée comme les précédentes) : (1) dock Ressources Constructel (menu Database › Constructel Bridge, menu et bouton de la barre d'outils), catalogue Constructel lu sur `http://192.168.160.31:9080/` sans proxy ; (2) fournisseur Processing Constructel, identifiants `constructel:<nom>`, utilisables dans le modeleur et en lot ; (3) copie locale vérifiée par l'empreinte `sha256` de `metadata.ini`, zip non conforme jamais chargé (version précédente conservée et signalée) ; (4) hors connexion sur la dernière copie ; (5) doublons avec Resource Sharing signalés, rien n'est supprimé ; (6) filtre `projets=` : collection masquée dans le dock et la boîte à outils hors du projet métier, tout est proposé sans identité (A1) ; côté serveur : catalogue du lot 1 (`sha256=`), aucune migration Farois. Puis bumper `version=2.3.0` et mettre à jour `test_bridge20_i18n.py`.
- [ ] **Step 4 : vérifier** `python3 -m pytest -q` → vert (aucune clé orpheline nouvelle) et `QT_QPA_PLATFORM=offscreen python3 plugin-repo/packages/constructel_bridge_tests/smoke_real_qt.py` → `SMOKE OK`.
- [ ] **Step 5 : commit** `chore(bridge): version 2.3.0 preparee (panneau Ressources, lot 2), revue i18n` — sans `release.py` (GO de Simon).

---

## Recette manuelle avant GO (hors plan d'exécution, pour Simon)

QGIS 3.28 et QGIS 4.x : ouvrir le dock, lire le catalogue réel, exécuter Layers to Atlas depuis le dock et depuis la boîte à outils (`constructel:layers_to_atlas`), couper le réseau puis redémarrer (outils présents, « Hors connexion · copie du … »), poste QGIS 3 avec la collection Resource Sharing installée (doublon signalé).
