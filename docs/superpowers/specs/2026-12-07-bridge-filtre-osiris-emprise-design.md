# Filtrer OSIRIS sur l'emprise du projet — design

Date : 2026-12-07 · Statut : décisions de Simon du 07/12/2026, à recetter
Version visée : Bridge **2.5.0** (après la 2.4.2).
Dépôts : `qgis_repo` (ce lot) ; `Farois` (autre lot : colonne et vue, contrat § 3).

## 1. Problème

La base Farois va de nouveau contenir tout OSIRIS pour la Région
(≈ 118 000 worksites au lieu de 16 000), sans filtre géographique à l'import.
Dans QGIS tout est affiché. Il faut pouvoir, d'un clic, ne garder que les
objets OSIRIS qui concernent les opérateurs du projet.

Étude préalable : un filtre par attribut précalculé coûte 21-25 ms en vue
Région, une sous-requête spatiale 2,7 à 3,3 s. **Pas de filtre spatial.**

## 2. Décisions (Simon, 07/12/2026)

| Sujet | Décision |
|---|---|
| Défaut | Bascule **désactivée** à la création d'un projet (« dans QGIS, tout afficher »), activable en un clic. |
| Marge | 200 m autour des MRO, calculée par Farois ; le Bridge n'en sait rien. |
| Couches | Les 7 couches OSIRIS du catalogue : `frozen_zones`, `worksites`, `chantiers_autorises`, `phases_in_progress`, `hypercoordination_zones`, `deviations`, `events`. |
| Opérateur sans emprise | Bascule **grisée avec un message** ; tout reste affiché. |
| Portée | Emprise de l'**opérateur** (identique pour tous), pas le périmètre MRO du login. |
| Plusieurs opérateurs | Une seule bascule ; filtre sur l'union des opérateurs **qui ont une emprise**, le message nomme ceux qui n'en ont pas ; aucun n'en a : grisée. |

## 3. Contrat avec la base

- `operator_codes text[]` sur les sept tables `osiris.*` (codes de
  `ref.operateurs.code`, vide ou NULL si aucun opérateur concerné).
- Vue `osiris.v_operator_footprint_status(operator_code, schema_name,
  has_footprint, buffer_m, computed_at)`, une ligne par opérateur actif doté
  d'un schéma, lisible par les rôles QGIS.
- Filtre posé : `"operator_codes" && ARRAY['WYRE']::text[]`.
- Le projet connaît ses opérateurs par schéma (`bridge/operator`) ; le code
  se lit dans la vue (`schema_name` → `operator_code`).
- `osiris.v_frozen_zones_communs` (repli) n'aura jamais la colonne.
- Logins communs (`ftth_reader_communs`), décision de Simon du 08/12 (Farois
  PR #1655) : SELECT retiré sur trois tables, lues à la place par trois vues
  sans `operator_codes`, sur le patron de `v_frozen_zones_communs` (mêmes
  clé `ogc_fid` et géométrie `geom`, noms fixés) :
  `hypercoordination_zones` → `v_hypercoordination_zones_communs`,
  `deviations` → `v_deviations_communs`, `events` → `v_events_communs`.

## 4. Comportement

Révisé le 07/12 après la revue de la PR #63 (règles A à F).

- **Détection, purement catalogue** : à la connexion, trois lectures.
  1. Colonnes : `pg_attribute`/`pg_class`/`pg_namespace`, liste des tables
     `osiris.*` parmi les 7 qui portent `operator_codes` (non supprimée).
  2. Vue : `has_schema_privilege(n.oid, 'USAGE') AND
     has_table_privilege(c.oid, 'SELECT')` sur les oid du catalogue (pas de
     `to_regclass`, qui échoue sans USAGE sur le schéma).
  3. Lecture de la vue (`ORDER BY operator_code, schema_name`) seulement si
     elle est lisible ; les lignes rejetées sont journalisées.
  Échec des lectures : rien n'est connu, aucune couche n'est touchée.
  Hors connexion Bridge : idem (aucune réparation possible).
- **Couche concernée** : fournisseur `postgres`, source `osiris.<une des 7>`,
  quel que soit son groupe ou son nom. Les vues de repli `osiris.v_*_communs`
  ne sont jamais concernées (`osiris_table_of` rend None) : ni filtrées, ni
  réparées, ni nommées dans un message, même si la couche porte le nom de la
  table. Présence de la colonne : catalogue de
  la base connectée si la couche vient de cette base (même hôte Bridge, même
  `dbname`, même port ; port absent = 5432), sinon champs de la couche.
- **État** : propriété de projet `bridge/osiris_footprint_filter` (`"1"`,
  absente ou `"0"` = désactivé). Marque de couche
  `constructel_bridge/osiris_filter` = texte du filtre posé par le Bridge.
  Comparaison canonique (blancs normalisés), car QGIS peut réécrire le texte
  à l'enregistrement.
- **Passage explicite / implicite** : explicite = clic sur la bascule ;
  implicite = ouverture d'un projet Bridge, connexion, fin d'un chargement
  depuis l'accueil, couche OSIRIS ajoutée, fin d'édition. Rien hors projet
  Bridge (`bridge/operator` ou `bridge/version`).
- **A. Jamais coincé.**
  - Réparation : un filtre égal à la marque, sur une table **sans** la
    colonne dans la base connectée, est retiré d'office, même en implicite.
    Un seul avertissement par lecture de projet ou par passage (FR/EN/PT) :
    les couches réparées par `layersAdded` sont regroupées jusqu'au `sync` de
    la lecture ou, à défaut, jusqu'au retour à la boucle Qt
    (`QTimer.singleShot(0)`). La propriété de projet n'est pas modifiée.
  - Couche invalide : `setSubsetString` refusé par QGIS ; le retrait
    reconstruit la source sans `sql=` (`setDataSource`, découpage
    `parse_datasource` du dépôt, à l'octet près).
  - Tant qu'une couche porte un filtre du Bridge, la bascule est visible,
    cochée et décochable, même sans vue ni emprise ; décocher retire sans
    relire la vue. Grisée seulement s'il n'y a aucun filtre du Bridge.
- **B. Implicite prudent** : un passage implicite ne retire un filtre que par
  réparation. Une perte d'emprise ou une vue vide ne retire rien ; un
  changement d'opérateurs ne fait qu'élargir (nouveaux codes ⊇ anciens),
  sinon le filtre est gardé (issue `KEPT`, journalisée avec les codes posés
  et les codes voulus, jamais dans la barre de messages). La vue est relue au
  clic d'activation.
- **C. Messages** : filtre de l'utilisateur, couche en édition, refus de
  QGIS → journal seulement en implicite ; barre de messages seulement au
  clic et pour la réparation.
- **D. Filtre vidé à la main** : la marque est abandonnée et une exclusion
  est mémorisée sur la couche (`constructel_bridge/osiris_filter_excluded`),
  respectée en implicite. Seul un clic d'activation repose partout et efface
  les exclusions. Un filtre retouché à la main devient celui de la personne :
  jamais modifié ni vidé.
- **E. Couche en édition** : sautée et citée ; un `editingStopped` à usage
  unique ajuste la couche à la fin de l'édition selon l'état courant.
  L'attente porte sur l'objet couche, pas seulement sur son identifiant
  (stable dans les projets Bridge) : une couche rechargée sous le même
  identifiant est de nouveau surveillée. Toutes les attentes sont débranchées
  sur `QgsProject.cleared` et au déchargement.
- **Jamais bloquant** : `refresh_action` et chaque passage sont protégés ;
  toute erreur est journalisée ; projet et couches s'ouvrent comme avant.

- **Repli des logins communs** (`CATALOG_FALLBACKS`, mécanisme de la
  2.1.1) : à la connexion, une requête catalogue décide couche par couche ;
  la vue n'est lue que si la session ne peut pas lire la table **et** peut
  lire la vue. Base sans ces vues (toutes les bases au 08/12) : les tables,
  comportement inchangé. La couche de repli garde la clé du catalogue, le
  nom de la table (libellés et traductions), le style embarqué de la clé, le
  groupe OSIRIS et la détection « déjà chargée ». Un login communs n'a pas
  d'opérateur : la bascule y est grisée (« projet sans opérateur »).

## 5. Interface

Action à cocher « Filtrer OSIRIS sur l'emprise du projet » dans le menu
déroulant du bouton Constructel Bridge et dans Base de données › Constructel
Bridge, juste après « Accueil · charger les couches ». Grisée, son libellé
porte la raison (projet sans opérateur, opérateurs sans emprise, emprise
indisponible) : lisible sans survol, y compris dans le menu Base de données.
Infobulles affichées seulement si la bascule est visible. Libellés FR / EN /
PT. L'action est détruite (`deleteLater`) au déchargement.

Raison de l'emplacement : geste de travail sur la carte, sans ouvrir la
fenêtre d'accueil ; le menu existe dans QGIS 3.28 à 4.x ; il n'est pas dans le
dock Ressources (que la 2.4.2 remanie).

## 6. Recette réservée à un vrai QGIS (3.28, 3.44, 4.x)

Ce que les doublures et la fumée Qt ne peuvent pas trancher :

- **R1** : couche PostGIS dont le `sql=` cite une colonne absente. Est-elle
  invalide, ou valide et vide ? La réparation doit la rendre entière dans les
  deux cas.
- **R2** : `setDataSource` sur une couche invalide conserve-t-il style,
  étiquettes et formulaires ? `storedSubsetString` ne ressuscite-t-il pas le
  filtre (enregistrement puis réouverture) ?
- **R3** : aller-retour exact du texte `sql=` à l'enregistrement, guillemets
  compris en QGIS 4 ; la marque doit encore correspondre (comparaison
  canonique).
- **R4** : état « modifié » du projet après une réparation, à l'ouverture et
  à la connexion.
- **R5** : login communs sur une base où Farois a posé les trois vues :
  zones de gel, hypercoordinations, déviations et événements chargés par
  les vues `v_*_communs` (nom, style et groupe d'origine, « déjà
  chargée » à la réouverture de l'accueil), sans bascule de filtre
  utilisable ; login ordinaire sur la même base : les tables.
- Aussi : `editingStopped` réel ; ordre du menu Base de données et
  `deleteLater` au rechargement du plugin ; infobulles ; rôle sans USAGE sur
  `osiris` ; QField / QFieldSync ; performance sur un gros projet.

## 7. Hors périmètre

- Filtre par périmètre MRO du login (décision 5).
- Toute requête spatiale côté Bridge.
- QField : le filtre est enregistré dans la source de la couche du projet ;
  sa prise en compte par QField est à recetter.

## 8. Déploiement

- **Ordre** (révisé le 08/12, décision des vues communs ci-dessous) : Bridge
  2.5.0 publié et diffusé sur **tous** les postes **avant** la migration
  Farois (colonne `operator_codes` sur les 7 tables et vue
  `osiris.v_operator_footprint_status`) en production ; publication sur GO de
  Simon. Sans le contrat, la 2.5.0 se comporte comme la 2.4.2 (bascule
  masquée), donc la publier d'abord ne change rien pour les postes. Un projet
  enregistré avec le filtre puis ouvert sur une base sans la colonne est
  réparé par le plugin (règle A).
- **Postes restés en 2.4.1** : un projet enregistré avec le filtre actif
  garde son `sql=` dans la source des couches ; ouvert en 2.4.1, le filtre
  reste actif sans bascule pour l'enlever (seul recours : vider le filtre à
  la main). Prévoir la mise à jour de **tous** les postes en 2.5.0.
- **Vues communs** : publier la 2.5.0 aux postes des logins communs **avant**
  la migration Farois qui retire leur SELECT sur les trois tables. Sinon,
  un Bridge 2.4.x sur ces postes charge les tables et obtient des couches
  invalides (droits refusés). Un projet déjà enregistré qui cite
  `osiris.events` (ou les deux autres) n'est **pas** réécrit vers la vue,
  comme pour les zones de gel depuis la 2.1.1 : la couche y sera invalide.
  Il faut la retirer et la recharger depuis l'accueil.
- **Ne jamais retirer la colonne** en production une fois la 2.5.0 diffusée :
  la réparation (règle A) le rattrape sur une couche connectée au Bridge,
  mais pas un projet ouvert hors connexion ni QField.
