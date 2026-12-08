# Constructel Bridge — panneau « Ressources » : scripts et modèles Processing partagés

Date : 2026-12-01 · Base : Constructel Bridge 2.2.0 (`origin/main` 44527b9) · Branche de cadrage : `docs/bridge-ressources-processing`
Précédents : `2026-11-19-bridge-2.1-design.md` (projets QGIS enregistrés et partagés, neutralisation du code embarqué), dont ce document reprend les contraintes § 5 ; côté Farois, `sql/migrations/583_projet_qgis_projects.sql` (modèle de visibilité repris ici).

> **Amendée le 01/12 (soir)** par `2026-12-01-bridge-ressources-collections-design.md` : partage par **collections** (décisions 13 à 19), qui remplace les § 8.3, § 8.7 et les lots 4-5 du § 9 ci-dessous.

## 1. Intention

QGIS Resource Sharing, par lequel l'équipe distribue aujourd'hui ses outils Processing (`asbuilt_depth_geocoder`, `layers_to_atlas`, `merge_gpkg_by_jms`), n'existe plus sous QGIS 4. Le Bridge ne fait que configurer son dépôt (`bridge_onboarding.py`) ; il ne lit pas les collections.

On veut un **panneau ancré (dock) dans le Bridge** qui réunit les scripts et les modèles Processing, et qui sert aussi à les **partager entre utilisateurs**, chaque ressource étant globale, rattachée à un **projet métier** ou à un **projet QGIS** enregistré en base.

## 2. Objectifs

- Retrouver sous QGIS 3 comme sous QGIS 4 les outils Processing du catalogue Constructel, sans Resource Sharing.
- Les voir dans un dock « Ressources Constructel » **et** dans la boîte à outils Processing (fournisseur « Constructel »), utilisables dans le modeleur et en traitement par lot.
- Permettre à tout utilisateur au login nominatif de publier un script ou un modèle, et de le partager : moi seul, projet métier, personnes choisies ; rattachement facultatif à un projet QGIS enregistré en base.
- Ne jamais exécuter le script d'un autre utilisateur sans que celui qui l'exécute ait accepté **cette version** (§ 8.6).
- Fonctionner hors connexion sur la dernière copie récupérée, et sans erreur sur une base Farois qui n'a pas encore les tables (§ 8.3).

## 3. Non-objectifs

- Première version : pas de symboles, SVG de bibliothèque, images ni styles de couche. Les fichiers **joints** à un script ou un modèle (SVG, QML de sortie, README) sont pris en charge ; une bibliothèque de symboles/SVG viendra dans un second temps (§ 9, lot 7).
- Les styles de couche restent gérés par Farois (`farois styles init`, `public.layer_styles`).
- Pas de rattachement d'une ressource à un projet `.qgz` local (décision de Simon) : un `.qgz` local voit les ressources globales et celles de son projet métier.
- Pas de validation par un administrateur avant partage (décision de Simon : garde-fou par confiance, § 8.6).
- Pas de lien de version entre une ressource et la copie qu'un utilisateur en ferait.
- Pas d'écran Farois (webapp) pour les ressources dans cette spec.
- Pas de réécriture de `serve.py` en API authentifiée (approche C écartée, § 6).

## 4. Anti-objectifs (échec même si « ça marche »)

- Le code d'un script d'autrui s'exécute — y compris à l'**import** du module par le fournisseur Processing — avant que l'utilisateur ait accepté l'empreinte de cette version.
- Une nouvelle version d'un script déjà accepté s'exécute sans nouvelle acceptation.
- Une ressource privée, ou rattachée à un projet métier, est lisible par un login qui n'y a pas droit (la RLS est la seule barrière ; le filtrage côté Bridge n'est que de l'affichage).
- Un même outil apparaît deux fois dans la boîte à outils sans que l'utilisateur sache lequel est lequel (transition Resource Sharing, § 8.8).
- Une base sans les tables du lot 3 affiche une erreur, une boîte ou une trace à la connexion ou à l'ouverture du dock.
- Une session au login partagé appelle une fonction réservée aux logins nominatifs et montre l'erreur 42501 brute.
- Deux personnes mettent à jour la même ressource : la seconde écrase la première sans avoir été prévenue.
- Une couleur de fond codée en dur ; un dock ou un dialogue inutilisable en 1366×768.

## 5. Contraintes

Reprises de la spec 2.1 § 5 :

- QGIS **3.28 minimum** (Python 3.9) à **4.99** (Qt5/Qt6) ; enums qualifiés.
- Textes **FR / EN / PT** (`i18n/translations.py`), un appel `tr` littéral par clé (K11).
- Logique sans Qt dans des modules testables sans QGIS ; vues Qt testées sur les doublures **et** couvertes par la fumée Qt réel (`smoke_real_qt.py`), le dock et chaque nouveau dialogue compris.
- Mise en forme par la feuille de style du Bridge (`bridge_home_style`), aucune couleur de fond codée en dur.
- Publication par `release.py` sur GO de Simon, après la fumée Qt réel.

Propres à ce chantier :

- Le catalogue Constructel est servi en **HTTP simple**, filtrage IP, aucune identité : le Bridge le lit sur `http://192.168.160.31:9080/` (port du conteneur Docker, même adresse que celle donnée à Resource Sharing par le Bridge ; amendé le 01/12, l'ancienne adresse `:8080/resource-repo/` datait du nginx). Le plugin lui-même est distribué par le même serveur ; le catalogue a donc le même niveau de confiance que le plugin (risque accepté, § 11).
- Côté Farois : migration **N+1** au moment du lot (625 et 626 réservées, 627 prise au 01/12), avec son rollback ; règles du schéma `projet` (RLS forcée, écriture par fonctions `SECURITY DEFINER`, garde `check_projet_schema.sql`). Pas de trigger sur une table opérateur : les tables vivent dans `projet`.
- **Merge au fur et à mesure** (consigne de Simon du 01/12) : chaque lot du § 9 est une PR autonome, mergée dès qu'elle est prête, après les vérifications locales (Actions désactivé) ; un lot mergé ne doit rien casser des versions publiées.

## 6. Approches

| | Où vivent les ressources | Pour | Contre |
|---|---|---|---|
| A | Tout en base Farois (tables `projet.*`, RLS) ; les outils actuels deviennent des ressources « publiées » par CLI | Un seul chemin, droits déjà éprouvés (mig 583) | Il faut un login Farois actif pour recevoir le moindre outil, alors que Resource Sharing sert le catalogue sans identité |
| **B — retenue** | **Catalogue officiel en HTTP (`resource-repo`) + ressources partagées par les utilisateurs en base** | Catalogue accessible sans login, chaîne de publication actuelle conservée (`package_collection.py`, listes autorisées) ; partages scopés par la RLS | Deux sources, deux synchronisations, à présenter comme un seul dock |
| C | `serve.py` étendu en API authentifiée | — | Refaire LDAP et les droits par projet métier en double de la base ; écartée |

Simon a choisi **B** le 01/12.

## 7. Décisions de Simon (01/12/2026)

1. Une ressource peut être globale, rattachée à un **projet métier** ou à un **projet QGIS**.
2. **Tout utilisateur au login nominatif** peut publier et partager scripts et modèles.
3. Garde-fou : **confiance par version** — au premier lancement d'un script d'autrui ou après une modification, l'utilisateur voit l'auteur, la date et le code et accepte cette empreinte ; les scripts du catalogue officiel sont de confiance d'office.
4. Périmètre : **scripts + modèles d'abord** (avec leurs fichiers joints) ; symboles et SVG ensuite ; styles chez Farois.
5. Rattachement à un projet QGIS : **projets enregistrés en base seulement** (`projet.qgis_projects`).
6. Stockage : **hybride B**.
7. Merge au fur et à mesure.
8. **Pas de partage « tout le monde »** par un utilisateur : le global, c'est le catalogue officiel ; pour toucher tout le monde, l'équipe SIG y reprend la ressource.
9. **Départ d'un collaborateur** : ses ressources suivent le transfert et la purge prévus pour ses projets QGIS (mig 583).
10. **Identifiants `script:<nom>` de Resource Sharing** : nouveaux identifiants dans le fournisseur Constructel, avec une aide à la migration des modèles du profil (§ 8.8).
11. **Filtre `projets=` dans le dock ET dans la boîte à outils** (01/12, lot 2) : une collection dont `projets=` ne croise aucun projet métier de la session n'est ni affichée dans le dock ni chargée dans le fournisseur « Constructel ». Sans identité (pas de session nominative, registre des projets métier illisible) : tout est affiché et chargé. Un modèle qui appelle un algorithme ainsi retiré reçoit le message clair du § 8.5.
12. **Dossier de la copie locale nommé par les 16 premiers caractères de l'empreinte** (01/12, lot 2) : `…/<id>/<sha256[:16]>/` (limite de 260 caractères des chemins Windows). L'empreinte complète reste dans l'index et est recalculée sur le contenu avant chaque chargement : aucune perte de sécurité.
13. **Dock retiré** (07/12, Bridge 2.4.2 ; amende le § 8.2 et la décision 11 pour sa partie « dock ») : le dock « Ressources Constructel » fait doublon avec la boîte à outils Processing (mêmes scripts, « Exécuter » des deux côtés) ; Simon choisit « Supprimer le dock ». Processing est le seul endroit où trouver et lancer les ressources, rangées par collection (`group()` du fournisseur « Constructel », « Mes ressources hors collection » pour les autres). Ce que seul le dock offrait passe par : un sous-menu « Ressources Constructel » du Bridge (état de la lecture, Actualiser les ressources, Ressources à approuver…, Nouvelle collection, Gérer les collections, Publier un fichier…, Journal des ressources) ; une annonce non bloquante dans la barre de messages pour les scripts à approuver (bouton « Examiner… », même dialogue de confiance) et pour la visibilité élargie (bouton « Gérer les collections Bridge… ») ; le journal « Constructel Bridge » pour les états (version conservée, indisponible, doublon Resource Sharing), une fois par état ; le clic droit Processing « Supprimer de Bridge… » ; « Ajouter à la collection » d'une ressource déjà publiée (sans nouvelle version, donc rien à réapprouver) → clic droit Processing « Ajouter à une autre collection Bridge… » sur MA ressource partagée `constructel:`, à côté de « Supprimer de Bridge… » (registre 4.4+ et menu Python 3.28–4.2) ; « Gérer la collection » d'une ressource → clic droit « Gérer les collections Bridge… », la collection de la ressource présélectionnée. « Voir le code » et « Détails » ne sont plus proposés hors du dialogue de confiance.
14. **Doublon chez l'auteur** (07/12, Bridge 2.4.2) : une ressource dont je suis l'auteur et dont la source liée sur ce poste (`links.json`) est dans un dossier de scripts (ou de modèles) de Processing n'est pas chargée une seconde fois sous « Constructel » : Processing la charge déjà (`script:` / `model:`). Une source hors de ces dossiers, disparue, ou une ressource d'autrui reste chargée.

## 8. Conception

### 8.1 Vocabulaire

- **Ressource** : un script Processing (`.py`, une classe `QgsProcessingAlgorithm`) ou un modèle (`.model3`), plus ses **fichiers joints** éventuels.
- **Catalogue Constructel** : les ressources publiées par l'équipe SIG dans `resource-repo` (HTTP).
- **Ressources partagées** : celles que les utilisateurs publient en base.
- Interface : jamais « projet » seul ; toujours « projet métier » ou « projet QGIS » (même règle qu'en 2.1).

### 8.2 Dock « Ressources Constructel »

> **Retiré en 2.4.2 (décision 13 du 07/12).** Section conservée pour l'historique.

Ouvert par une entrée du menu du Bridge et par un bouton de la barre d'outils ; état (visible, position) mémorisé par QGIS. Esquisse :

```
┌ Ressources Constructel ─────────────────────── ⟳ ┐
│ 🔍 Rechercher…                                    │
│ ▾ Catalogue Constructel                           │
│     ⚙ Géocodeur As-Built        1.5.0    ▶  ⋯     │
│     ⚙ Layers to Atlas           1.2.0    ▶  ⋯     │
│ ▾ Projet QGIS ouvert : « Tracé Ixelles »          │
│     ⧉ Contrôle profondeurs  (modèle) · mdupont ▶  │
│ ▾ Projet métier GOFIBER                           │
│     ⚙ Export B1         · jlemaire  ⚠ à approuver │
│ ▾ Partagées avec moi                              │
│ ▾ Mes ressources                    [+ Publier…]  │
│ Hors connexion · copie du 01/12 14:32             │
└───────────────────────────────────────────────────┘
```

- Groupes : Catalogue Constructel ; Projet QGIS ouvert (si le projet courant vient de `projet.qgis_projects`) ; un groupe par projet métier accessible ; Partagées avec moi ; Mes ressources. Groupe vide masqué. Une ressource visible à plusieurs titres n'apparaît qu'une fois, dans le premier groupe de cet ordre.
- Ligne : type (script / modèle), nom, version ou auteur, état (à jour, mise à jour disponible, à approuver, indisponible hors connexion).
- Actions : **Exécuter** (dialogue Processing standard) ; menu ⋯ : Ouvrir dans le modeleur ou l'éditeur de scripts (copie locale), Voir le code, Détails (auteur, date, version, empreinte, partage), et pour ses propres ressources Mettre à jour, Partager, Supprimer.
- ⟳ relit les deux sources ; lecture automatique à l'ouverture du dock, à la connexion et à l'ouverture d'un projet QGIS.

### 8.3 Ressources partagées en base (Farois, lot 3)

Proposition de modèle, calquée sur la mig 583 (le constructeur ajuste les noms) :

- `projet.processing_resources` : `id`, `name` (unique par propriétaire), `kind` (`script` | `model`), `content` (texte du `.py` ou du `.model3`), `owner`, `projet_id` (nullable, FK `projet.projets`, `ON DELETE SET NULL`), `share_project`, rattachement facultatif à un projet QGIS (FK vers `projet.qgis_projects (name, owner)`, `ON DELETE SET NULL`), `version` (concurrence, même contrat FP409 que les projets QGIS), `sha256` (empreinte de la ressource **et** de ses joints, calculée par la base), `created_at`, `updated_at`, `updated_by`, `description`.
- `projet.processing_resource_files` : fichiers joints (`resource_id`, `path` relatif sans `..`, `content bytea`).
- `projet.processing_resource_shares` : partages nominatifs (`username`), comme `qgis_project_shares` mais **sans `can_edit`** : seul le propriétaire écrit une ressource en première version (§ 11).
- **Visibilité** : propriétaire ; ayants droit du projet métier si `share_project` ; personnes choisies ; et, si rattachée à un projet QGIS, **ceux qui peuvent ouvrir ce projet QGIS**. RLS forcée ; même précaution qu'en 583 contre la récursion des politiques (recopier les clés plutôt que relire l'autre table).
- **Écriture** uniquement par fonctions `SECURITY DEFINER` (enregistrer, partager, supprimer), réservées au login nominatif ; refus traduits côté Bridge (pas de 42501 brut).
- **Limites** (base **et** Bridge) : extensions autorisées (`.py` ou `.model3` en principal ; joints `.svg .qml .png .txt .md .json .csv`), taille par fichier et nombre de joints plafonnés (valeurs : au constructeur, de l'ordre de 1 Mo et 20 joints).
- Le rattachement à un projet QGIS exige d'avoir le droit de **modifier** ce projet QGIS (propriétaire ou partage « peut modifier », `projet.fn_qgis_project_editable`) : un simple lecteur ne fait pas apparaître ses scripts chez les autres lecteurs du projet.
- **Départ d'un collaborateur** (décision 9) : les ressources suivent le transfert de propriété et la fenêtre de purge des projets QGIS de la mig 583 (mêmes fonctions d'administration étendues ou fonctions sœurs, au constructeur) ; les clés vers `projet.qgis_projects` suivent le changement de propriétaire (`ON UPDATE CASCADE`, comme les partages en 583). Un transfert ne change ni l'identifiant d'algorithme (§ 8.5) ni l'empreinte ; la nouvelle version suivante, écrite par le nouveau propriétaire, redevient « à approuver » chez les autres.
- **Base sans ces tables** : le Bridge le détecte une fois à la connexion (comme le schéma `projet` en 2.1) et masque les groupes et le bouton Publier, sans message.

### 8.4 Catalogue Constructel (resource-repo, lot 1)

- Format inchangé et **compatible Resource Sharing** tant que des postes QGIS 3 l'utilisent : `metadata.ini` + `collections/<id>.zip`.
- Clés ajoutées par collection : `sha256=` (empreinte du zip, écrite par `package_collection.py`), `version=` (déjà présente pour deux collections, rendue obligatoire pour les collections Processing), et facultativement `projets=` (codes de projets métier : filtre du dock et du fournisseur, décision 11 ; ce n'est pas une barrière de sécurité, elle reste dans la base, cf. le géocodeur As-Built qui vérifie lui-même le scope PROJET GOFIBER).
- Le Bridge ne retient d'une collection que `processing/*.py`, `models/*.model3` et les joints de la collection ; il ignore le reste en première version.
- `package_collection.py` reçoit une liste autorisée pour `merge_gpkg_by_jms` ; toutes les collections Processing ont leur zip.
- Déploiement constaté : le serveur sert `./resource-repo` du checkout du VPS (volume `docker-compose.yml`), rafraîchi par le hook post-receive du dépôt git :9082, qui reconstruit les zips. Les zips sont des produits de construction (`scripts/build_resource_zips.sh`, `package_collection.py`) : le lot 1 n'en committe pas de nouveaux, et merger ne met rien en ligne ; la mise en ligne du catalogue enrichi reste sur GO de Simon. Comme elle sert aussi les postes QGIS 3 sous Resource Sharing, le lot 1 vérifie que Resource Sharing lit toujours `metadata.ini` avec les nouvelles clés.
- Sans identité (hors connexion jamais connecté, login partagé), le filtre `projets=` ne s'applique pas : la collection est affichée.

### 8.5 Copie locale et fournisseur Processing

- Copie locale dans le profil QGIS (`<profil>/constructel_bridge/resources/<source>/<id>/<sha256[:16]>/…`, décision 12), une arborescence par version ; l'index de la dernière lecture réussie y est gardé pour le hors connexion.
- Une ressource partagée que la dernière lecture réussie ne renvoie plus (accès retiré, supprimée) est retirée du fournisseur et sa copie locale purgée. Hors connexion, la copie reste utilisable jusqu'à la prochaine lecture réussie.
- **Fournisseur Processing « Constructel »** enregistré par le Bridge : il charge les modèles (`QgsProcessingModelAlgorithm`) et **seulement les scripts de confiance** (§ 8.6). Charger un script = exécuter son module : un script non approuvé n'est jamais importé.
- Les joints sont posés à côté du script dans la copie locale (un script qui lit `os.path.dirname(__file__)` continue de fonctionner).
- Identifiants d'algorithme **stables d'un poste à l'autre et indépendants du propriétaire** (un transfert, décision 9, ne doit casser aucun modèle qui les appelle) : `constructel:<name>` pour le catalogue ; pour une ressource partagée, dérivé de son identifiant en base, jamais du login (règle exacte au constructeur). Le nom affiché reste le nom choisi par l'auteur.
- Un modèle qui appelle un algorithme absent (script non approuvé, ressource devenue invisible) : message clair à l'exécution, pas d'échec silencieux.

### 8.6 Confiance par version

- De confiance d'office : le catalogue Constructel, et les versions dont on est soi-même l'auteur (`updated_by` = soi, pas seulement `owner` = soi : défense en profondeur si l'édition déléguée arrive un jour).
- Script d'autrui : état « à approuver » tant que l'empreinte `sha256` courante n'est pas acceptée sur ce profil QGIS. Exécuter ou ouvrir → dialogue : auteur, date de la version, partage, **code complet en lecture seule** (et liste des joints), boutons « Faire confiance à cette version » / Annuler.
- Acceptation mémorisée par profil (`QgsSettings`, clé = identifiant de la ressource, valeur = empreinte). Une nouvelle version redevient « à approuver ».
- Modèles d'autrui : pas d'étape de confiance (un `.model3` ne contient pas de Python) ; ils n'appellent que des algorithmes déjà chargés, donc jamais un script non approuvé.

### 8.7 Publier, mettre à jour, partager

- **Publier…** : choisir un `.py` ou un `.model3` (dossiers Processing du profil proposés par défaut), des joints facultatifs, un nom, une description, la visibilité (moi seul / projet métier / personnes choisies, avec l'autocomplétion des personnes de la 2.1) et, si le projet courant est un projet QGIS en base, la case « Rattacher à ce projet QGIS ».
- Login nominatif exigé, comme pour enregistrer un projet QGIS (2.1).
- **Mettre à jour** : même dialogue prérempli ; conflit de version → même choix qu'en 2.1 (autre nom ou écraser).
- Partager et supprimer : ses propres ressources seulement.

### 8.8 Transition depuis Resource Sharing

- QGIS 4 : le Check-in ne propose plus Resource Sharing.
- QGIS 3 : tant que la bibliothèque de symboles/SVG n'est pas dans le dock (lot 7), le Check-in garde Resource Sharing pour ces ressources-là.
- Doublons : si un outil du catalogue est aussi installé par Resource Sharing (fournisseur « Scripts »), le dock le signale sur la ligne et explique comment retirer la collection dans Resource Sharing. Le Bridge ne supprime rien dans le profil de lui-même.
- **Aide à la migration des identifiants** (décision 10) : le Bridge repère les modèles du dossier Modèles du profil qui citent `script:<nom>` d'un outil du catalogue et propose de les réécrire en `constructel:<nom>`, avec une copie de sauvegarde de chaque fichier modifié ; jamais sans accord, jamais hors du profil. Un modèle hors profil (envoyé par courriel, dans un `.qgz`) reste à corriger à la main ; le message de doublon le dit.

## 9. Découpage en lots (une PR chacun, mergée au fur et à mesure)

| Lot | Dépôt | Contenu | Dépend de |
|---|---|---|---|
| 0 | qgis_repo | Cette spec | — |
| 1 | qgis_repo (`resource-repo`) | Clés `sha256`/`version`/`projets`, liste autorisée `merge_gpkg_by_jms`, zips de toutes les collections Processing ; compatible Resource Sharing | 0 |
| 2 | qgis_repo (Bridge) | Copie locale, fournisseur « Constructel », dock en lecture du **catalogue** seul, hors connexion, doublons signalés | 1 |
| 3 | farois | Migration N+1 : tables, RLS, fonctions (dont transfert et purge au départ), rollback, garde `check_projet_schema.sql` | 0 (indépendant de 1-2) |
| 4 | qgis_repo (Bridge) | Lecture des ressources partagées, groupes du dock, confiance par version, détection base sans tables | 2, 3 |
| 5 | qgis_repo (Bridge) | Publier, mettre à jour, partager, supprimer | 4 |
| 6 | qgis_repo (Bridge) | Check-in : Resource Sharing retiré sous QGIS 4 ; aide à la migration `script:` → `constructel:` | 2 |
| 7 | plus tard | Symboles et SVG de bibliothèque dans le dock | 2 |

- Lots 1 et 3 parallélisables ; au plus deux agents de dev et un seul banc Docker à la fois (charge machine du poste WSL).
- Chaque PR Bridge : pytest + fumée Qt réel verte avant merge. Chaque PR Farois : cliquets locaux avant merge.
- **Merger n'est pas publier** : la publication du Bridge (`release.py`) et le déploiement de la migration en prod restent sur GO de Simon. Ordre de prod : migration du lot 3 avant toute publication contenant le lot 4.

## 10. Laissé au constructeur

- Noms exacts des tables, fonctions et clés de réglage ; règle exacte des identifiants d'algorithme stables (§ 8.5).
- Valeurs des plafonds de taille et de nombre de joints.
- Format de l'index local et politique de purge des anciennes versions de la copie locale.
- Icônes et libellés précis du dock (dans les trois langues).

## 11. Choix faits pendant le cadrage (à vérifier par Simon)

- Le catalogue HTTP est de confiance d'office, au même titre que le plugin servi par le même serveur ; l'empreinte `sha256` du `metadata.ini` protège contre un zip corrompu, pas contre un serveur compromis.
- Pas d'étape de confiance pour les modèles.
- Une ressource rattachée à un projet QGIS est visible de ceux qui peuvent ouvrir ce projet QGIS.
- Le dock alimente la boîte à outils Processing au lieu de la remplacer.
- Côté base, pas de drapeau « publié » : l'officiel, c'est le catalogue HTTP.
- Pas d'édition déléguée (`can_edit`) en première version : seul le propriétaire met à jour sa ressource.
- Rattacher une ressource à un projet QGIS exige le droit de modifier ce projet, pas seulement de l'ouvrir.
- Accès retiré : purge de la copie locale à la prochaine lecture réussie.
- Filtre `projets=` ignoré sans identité (collection affichée).
- Lot 1 : zips non committés (produits de construction), mise en ligne du catalogue sur GO.
