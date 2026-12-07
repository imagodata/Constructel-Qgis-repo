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
  quel que soit son groupe ou son nom. Présence de la colonne : catalogue de
  la base connectée si la couche vient de cette base (même hôte Bridge, même
  `dbname`), sinon champs de la couche.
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
    Avertissement une fois (FR/EN/PT) ; la propriété de projet n'est pas
    modifiée.
  - Couche invalide : `setSubsetString` refusé par QGIS ; le retrait
    reconstruit la source sans `sql=` (`setDataSource`, découpage
    `parse_datasource` du dépôt, à l'octet près).
  - Tant qu'une couche porte un filtre du Bridge, la bascule est visible,
    cochée et décochable, même sans vue ni emprise ; décocher retire sans
    relire la vue. Grisée seulement s'il n'y a aucun filtre du Bridge.
- **B. Implicite prudent** : un passage implicite ne retire un filtre que par
  réparation. Une perte d'emprise ou une vue vide ne retire rien ; un
  changement d'opérateurs ne fait qu'élargir (nouveaux codes ⊇ anciens),
  sinon le filtre est gardé. La vue est relue au clic d'activation.
- **C. Messages** : filtre de l'utilisateur, couche en édition, refus de
  QGIS → journal seulement en implicite ; barre de messages seulement au
  clic et pour la réparation.
- **D. Filtre vidé à la main** : la marque est abandonnée et une exclusion
  est mémorisée sur la couche (`constructel_bridge/osiris_filter_excluded`),
  respectée en implicite. Seul un clic d'activation repose partout et efface
  les exclusions. Un filtre retouché à la main devient celui de la personne :
  jamais modifié ni vidé.
- **E. Couche en édition** : sautée et citée ; un `editingStopped` à usage
  unique (débranché au déchargement) ajuste la couche à la fin de l'édition
  selon l'état courant.
- **Jamais bloquant** : `refresh_action` et chaque passage sont protégés ;
  toute erreur est journalisée ; projet et couches s'ouvrent comme avant.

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

## 6. Hors périmètre

- Filtre par périmètre MRO du login (décision 5).
- Toute requête spatiale côté Bridge.
- QField : le filtre est enregistré dans la source de la couche du projet ;
  sa prise en compte par QField est à recetter.

## 7. Déploiement

- **Ordre** : migration Farois (colonne `operator_codes` sur les 7 tables et
  vue `osiris.v_operator_footprint_status`) en production **avant** la
  publication de la 2.5.0. Sans le contrat, la 2.5.0 se comporte comme la
  2.4.1 (bascule masquée).
- **Postes restés en 2.4.1** : un projet enregistré avec le filtre actif
  garde son `sql=` dans la source des couches ; ouvert en 2.4.1, le filtre
  reste actif sans bascule pour l'enlever (seul recours : vider le filtre à
  la main). Prévoir la mise à jour de **tous** les postes en 2.5.0.
- **Ne jamais retirer la colonne** en production une fois la 2.5.0 diffusée :
  la réparation (règle A) le rattrape sur une couche connectée au Bridge,
  mais pas un projet ouvert hors connexion ni QField.
