# Panneau Ressources — lot 1 : catalogue Constructel enrichi — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** donner à chaque collection Processing du catalogue `resource-repo` une version, une empreinte de contenu vérifiée et un filtre d'affichage par projet métier, sans rien casser pour les postes QGIS 3 qui lisent ce catalogue avec Resource Sharing.

**Architecture :** `package_collection.py` devient la source de vérité. Il connaît la liste autorisée de chaque collection Processing, calcule une empreinte **du contenu** (et non des octets du zip, que le hook post-receive du serveur reconstruit avec d'autres horodatages), la vérifie contre `metadata.ini` et sait la réécrire. Des tests cliquets sur le dépôt réel garantissent que `metadata.ini`, les fichiers sur disque et les listes autorisées restent d'accord. Le zip construit par le serveur (`scripts/build_resource_zips.sh`) donne la même empreinte.

**Tech Stack :** Python 3.9+ (stdlib : `hashlib`, `configparser`, `zipfile`), pytest, bash.

**Spec :** `docs/superpowers/specs/2026-12-01-bridge-ressources-processing-design.md` (§ 8.4, § 9 lot 1, § 11).

## Global Constraints

- Format **compatible Resource Sharing** : `metadata.ini` + `collections/<id>.zip`. Aucune clé existante n'est renommée ni retirée. Les nouvelles clés sont de simples `clé=valeur` sans `%`, pour que le `ConfigParser()` par défaut (interpolation de base) les lise.
- Clés ajoutées : `sha256=` (empreinte du contenu, § Task 1), `version=` (obligatoire pour toute collection Processing), `projets=` (facultatif, codes de projets métier séparés par des virgules, ex. `GOFIBER`).
- Collection Processing = collection dont la liste autorisée contient au moins un `processing/*.py` ou un `models/*.model3`.
- Les zips sont des produits de construction : aucun nouveau zip n'est committé. Les 4 zips déjà suivis par git ne sont pas touchés : les retirer est hors périmètre.
- Merger ne met rien en ligne. La mise en ligne (push vers le dépôt git :9082 ou pull sur le VPS) se fait sur GO de Simon, après une recette Resource Sharing sous QGIS 3.
- Tests : `python3 -m pytest -q resource-repo/tests` (429 tests verts sur `origin/main` cda7be2).
- Commits terminés par `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. Un fichier ajouté dans une collection sans être ajouté à sa liste autorisée : le serveur l'embarque dans le zip (`build_resource_zips.sh` zippe tout le dossier), et l'empreinte ne correspond plus. Le cliquet doit échouer en nommant le fichier. Test : `test_fichier_hors_liste_autorisee_signale` (Task 2).
2. Un `__pycache__` laissé par les tests de `asbuilt_depth_geocoder` dans le dossier de la collection : il ne doit ni casser le cliquet ni entrer dans un zip. Tests : `test_fichiers_collection_ignore_caches` (Task 1), `test_build_zips_ignore_caches` (Task 3).
3. Une collection modifiée sans mise à jour de `sha256=` : le cliquet échoue et donne la commande de correction. Test : `test_empreinte_perimee_signale_commande` (Task 1).
4. Une valeur avec `%` ajoutée à `metadata.ini` casserait Resource Sharing (interpolation). Test : `test_metadata_lisible_par_configparser_par_defaut` (Task 2).
5. Fins de ligne ou ordre des fichiers différents entre deux postes : l'empreinte porte sur les octets et sur des chemins POSIX triés, donc elle ne dépend ni de l'ordre de parcours ni du système. Test : `test_empreinte_independante_ordre` (Task 1).

---

### Task 1 : empreinte de contenu et vérification dans `package_collection.py`

**Files :**
- Modify : `resource-repo/package_collection.py`
- Test : `resource-repo/tests/test_catalogue_format.py` (nouveau)

**Interfaces :**
- Produces (utilisées par les Tasks 2 et 3, et reprises à l'identique par le Bridge au lot 2) :
  - `content_sha256(collection: Path, files: list[str]) -> str`
  - `collection_files(collection: Path) -> list[str]` : chemins POSIX relatifs, triés, de tous les fichiers du dossier, sauf `__pycache__/`, `*.pyc` et `.gitkeep`
  - `is_processing(files: list[str]) -> bool`
  - `set_metadata_key(text: str, section: str, key: str, value: str) -> str`
  - `main(name: str = DEFAULT_COLLECTION, update_sha: bool = False)`
  - `ALLOWLISTS["merge_gpkg_by_jms"]`

- [ ] **Step 1 : écrire les tests qui échouent** (chargement du module comme dans `tests/layers_to_atlas/test_package.py`, via `importlib.util.spec_from_file_location`)

```python
def test_empreinte_independante_ordre(tmp_path):
    (tmp_path / "processing").mkdir()
    (tmp_path / "processing/a.py").write_bytes(b"x = 1\r\n")
    (tmp_path / "README.txt").write_bytes(b"lisez-moi")
    h1 = pc.content_sha256(tmp_path, ["processing/a.py", "README.txt"])
    h2 = pc.content_sha256(tmp_path, ["README.txt", "processing/a.py"])
    assert h1 == h2 and len(h1) == 64
    (tmp_path / "processing/a.py").write_bytes(b"x = 1\n")
    assert pc.content_sha256(tmp_path, ["README.txt", "processing/a.py"]) != h1

def test_empreinte_depend_des_chemins(tmp_path):
    (tmp_path / "a.txt").write_bytes(b"ab"); (tmp_path / "b.txt").write_bytes(b"")
    (tmp_path / "c.txt").write_bytes(b"a");  (tmp_path / "d.txt").write_bytes(b"b")
    assert pc.content_sha256(tmp_path, ["a.txt", "b.txt"]) != pc.content_sha256(tmp_path, ["c.txt", "d.txt"])

def test_fichiers_collection_ignore_caches(tmp_path):
    (tmp_path / "processing/__pycache__").mkdir(parents=True)
    (tmp_path / "processing/x.py").write_text("")
    (tmp_path / "processing/__pycache__/x.cpython-311.pyc").write_bytes(b"")
    (tmp_path / "svg").mkdir(); (tmp_path / "svg/.gitkeep").write_text("")
    assert pc.collection_files(tmp_path) == ["processing/x.py"]

def test_is_processing():
    assert pc.is_processing(["processing/a.py", "README.txt"])
    assert pc.is_processing(["models/m.model3"])
    assert not pc.is_processing(["style/cadastral.qml"])

def test_set_metadata_key_remplace_et_ajoute():
    text = "[general]\ncollections=a,b\n\n[a]\nname=A\nversion=1.0.0\n\n[b]\nname=B\n"
    out = pc.set_metadata_key(text, "a", "version", "1.1.0")
    assert "[a]\nname=A\nversion=1.1.0\n" in out and out.count("version=") == 1
    out = pc.set_metadata_key(out, "b", "sha256", "f" * 64)
    assert out.endswith("[b]\nname=B\nsha256=" + "f" * 64 + "\n")
    out2 = pc.set_metadata_key(out, "a", "sha256", "0" * 64)
    assert out2.index("sha256=" + "0" * 64) < out2.index("[b]")

def test_empreinte_perimee_signale_commande(tmp_path, monkeypatch):
    # copie de metadata.ini + collection layers_to_atlas dans tmp_path, ROOT/COLLECTION monkeypatchés,
    # puis modification d'un octet de README.txt
    with pytest.raises(SystemExit) as exc:
        pc.main("layers_to_atlas")
    assert "sha256" in str(exc.value) and "--update-sha layers_to_atlas" in str(exc.value)
    pc.main("layers_to_atlas", update_sha=True)   # réécrit la ligne, puis repasse sans erreur
    pc.main("layers_to_atlas")
```

- [ ] **Step 2 : lancer et constater l'échec**

Run : `python3 -m pytest -q resource-repo/tests/test_catalogue_format.py`
Expected : FAIL (`AttributeError: module ... has no attribute 'content_sha256'`)

- [ ] **Step 3 : implémenter dans `resource-repo/package_collection.py`**

L'algorithme d'empreinte est imposé : le Bridge (lot 2) le refait à l'identique sur le contenu du zip.

```python
def content_sha256(collection: Path, files: list) -> str:
    digest = hashlib.sha256()
    for rel in sorted(files):
        data = (collection / rel).read_bytes()
        digest.update(rel.encode("utf-8") + b"\0" + str(len(data)).encode("ascii") + b"\0")
        digest.update(data)
    return digest.hexdigest()
```

- `ALLOWLISTS["merge_gpkg_by_jms"] = ["processing/merge_gpkg_by_jms.py", "style/measured_branch_enclosure.qml", "style/measured_duct_segment.qml", "style/measured_manhole.qml"]`.
- `set_metadata_key` travaille sur le texte ligne à ligne, pour garder les commentaires et la mise en forme de `metadata.ini` : il remplace `key=` dans la section, ou l'ajoute après la dernière ligne non vide de la section.
- Dans `main` : `version` est déjà exigée. Pour une collection Processing, `sha256` est exigée (absente = périmée, même message) et doit valoir `content_sha256(collection, files)`. Sinon `sys.exit("ERROR: sha256 périmé pour <name> (attendu <h>) ; lancer : python3 package_collection.py --update-sha <name>")`. Avec `update_sha=True`, `main` réécrit `metadata.ini` via `set_metadata_key` avant la vérification. Le zip local reste produit comme aujourd'hui.
- CLI : `python3 package_collection.py [--update-sha] [collection]`. Le message d'usage est mis à jour.

- [ ] **Step 4 : lancer les tests**

Run : `python3 -m pytest -q resource-repo/tests/test_catalogue_format.py`
Expected : PASS. Les tests existants `tests/*/test_package*.py` échouent tant que `metadata.ini` n'a pas ses `sha256=` : c'est attendu, la Task 2 les répare. Ne pas committer avant que la Task 2 soit verte.

### Task 2 : `metadata.ini` complété et cliquets sur le dépôt réel

**Files :**
- Modify : `resource-repo/metadata.ini`
- Test : `resource-repo/tests/test_catalogue_format.py`

**Interfaces :**
- Consumes : `content_sha256`, `collection_files`, `is_processing`, `ALLOWLISTS`, `main(name, update_sha)` (Task 1).

- [ ] **Step 1 : écrire les cliquets qui échouent** (sur `ROOT` réel, aucune copie)

```python
PROCESSING = ["asbuilt_depth_geocoder", "layers_to_atlas", "merge_gpkg_by_jms"]

def test_metadata_lisible_par_configparser_par_defaut():
    cp = configparser.ConfigParser()                      # interpolation de base, comme Resource Sharing
    cp.read(ROOT / "metadata.ini", encoding="utf-8")
    for name in cp["general"]["collections"].split(","):
        dict(cp[name.strip()])                            # lève InterpolationError si un % traîne

def test_collections_processing_couvertes():
    assert sorted(n for n in registered() if pc.is_processing(pc.collection_files(ROOT / "collections" / n))) == PROCESSING
    assert set(PROCESSING) <= set(pc.ALLOWLISTS)

@pytest.mark.parametrize("name", PROCESSING)
def test_fichier_hors_liste_autorisee_signale(name):
    assert pc.collection_files(ROOT / "collections" / name) == sorted(pc.ALLOWLISTS[name])

@pytest.mark.parametrize("name", PROCESSING)
def test_version_et_empreinte_a_jour(name):
    section = metadata()[name]
    assert re.fullmatch(r"\d+\.\d+\.\d+", section["version"])
    assert section["sha256"] == pc.content_sha256(ROOT / "collections" / name, pc.ALLOWLISTS[name])

def test_projets_format():
    for name in registered():
        value = metadata()[name].get("projets")
        if value is not None:
            assert re.fullmatch(r"[A-Z0-9_]+(,[A-Z0-9_]+)*", value)
    assert metadata()["asbuilt_depth_geocoder"]["projets"] == "GOFIBER"
```

Pour `test_fichier_hors_liste_autorisee_signale`, le message d'échec liste les fichiers en trop et ceux qui manquent : `assert ..., f"en trop : {extra} ; manquants : {missing}"`.

- [ ] **Step 2 : lancer et constater l'échec**

Run : `python3 -m pytest -q resource-repo/tests/test_catalogue_format.py`
Expected : FAIL sur `version`/`sha256` absents et sur `projets`.

- [ ] **Step 3 : compléter `metadata.ini`**

- `[merge_gpkg_by_jms]` : `version=1.0.0` (première version numérotée, contenu inchangé depuis 6e06560).
- `[asbuilt_depth_geocoder]` : `projets=GOFIBER`.
- `sha256=` des trois collections : `cd resource-repo && for c in asbuilt_depth_geocoder layers_to_atlas merge_gpkg_by_jms; do python3 package_collection.py --update-sha $c; done`.
- Les zips locaux produits par ces commandes ne sont pas committés (`git status` ne doit montrer que `metadata.ini`, `package_collection.py` et les tests ; `merge_gpkg_by_jms.zip`, suivi par git, est restauré par `git restore resource-repo/collections/merge_gpkg_by_jms.zip` s'il a changé).

- [ ] **Step 4 : lancer toute la suite du catalogue**

Run : `python3 -m pytest -q resource-repo/tests`
Expected : PASS, 429 + nouveaux tests.

- [ ] **Step 5 : committer les Tasks 1 et 2**

```bash
git add resource-repo/package_collection.py resource-repo/metadata.ini resource-repo/tests/test_catalogue_format.py
git commit -m "feat(catalogue): empreinte de contenu, version et filtre projets des collections Processing"
```

### Task 3 : zips du serveur sans caches, et même empreinte que `metadata.ini`

**Files :**
- Modify : `scripts/build_resource_zips.sh`
- Modify : `README.md` (section « Format du catalogue »)
- Test : `resource-repo/tests/test_catalogue_format.py`

**Interfaces :**
- Consumes : `content_sha256`, `ALLOWLISTS` (Task 1) ; `metadata.ini` à jour (Task 2).

- [ ] **Step 1 : écrire les tests qui échouent**

```python
def test_build_zips_ignore_caches(tmp_path):
    # copie de resource-repo/ (sans *.zip) et de scripts/build_resource_zips.sh dans tmp_path,
    # ajout de collections/asbuilt_depth_geocoder/processing/__pycache__/x.pyc
    subprocess.run(["bash", str(tmp_path / "scripts/build_resource_zips.sh")], check=True)
    with zipfile.ZipFile(tmp_path / "resource-repo/collections/asbuilt_depth_geocoder.zip") as z:
        assert not any("__pycache__" in n or n.endswith(".pyc") for n in z.namelist())

@pytest.mark.parametrize("name", PROCESSING)
def test_zip_serveur_meme_empreinte(tmp_path, name):
    # même construction que ci-dessus, puis extraction du zip dans tmp_path / "x"
    files = sorted(n for n in z.namelist() if not n.endswith("/"))
    assert pc.content_sha256(tmp_path / "x", files) == metadata()[name]["sha256"]
```

- [ ] **Step 2 : lancer et constater l'échec**

Run : `python3 -m pytest -q resource-repo/tests/test_catalogue_format.py -k "build_zips or zip_serveur"`
Expected : FAIL sur `test_build_zips_ignore_caches`.

- [ ] **Step 3 : dans le Python embarqué de `build_resource_zips.sh`, ignorer `__pycache__` (élagué de `dirs` pendant `os.walk`) et `*.pyc`, en plus de `.gitkeep`**

- [ ] **Step 4 : ajouter au `README.md` une section « Format du catalogue (Bridge) »**

Elle décrit les trois clés, la définition exacte de l'empreinte (chemins POSIX relatifs triés ; pour chaque fichier, `chemin UTF-8 \0 taille \0 octets`), la commande `--update-sha`, et rappelle qu'un fichier ajouté à une collection doit l'être aussi à `ALLOWLISTS`.

- [ ] **Step 5 : lancer toute la suite**

Run : `python3 -m pytest -q resource-repo/tests && python3 -m pytest -q`
Expected : PASS sur les deux. La seconde commande est la suite du Bridge (`pytest.ini`), qui doit rester inchangée.

- [ ] **Step 6 : committer, pousser, ouvrir la PR, merger**

```bash
git add scripts/build_resource_zips.sh README.md resource-repo/tests/test_catalogue_format.py docs/superpowers/plans/2026-12-01-bridge-ressources-lot1-catalogue.md
git commit -m "feat(catalogue): zips sans caches, format du catalogue documenté"
git push -u origin feat/catalogue-ressources-lot1
gh pr create   # titre « feat(catalogue): lot 1 du panneau Ressources … », corps : résumé + « mise en ligne sur GO, après recette Resource Sharing QGIS 3 »
gh pr merge --merge   # une fois les deux suites vertes en local (Actions désactivé)
```

Puis nettoyer le worktree (statut vide, `git log <branche> --not origin/main` vide).

## Après le merge (hors plan, sur GO de Simon)

- Recette sous QGIS 3 avec Resource Sharing : le dépôt « Constructel » se recharge et les 6 collections s'installent comme avant.
- Mise en ligne du catalogue enrichi : push vers le dépôt git :9082 (le hook reconstruit les zips) ou pull sur le VPS.
