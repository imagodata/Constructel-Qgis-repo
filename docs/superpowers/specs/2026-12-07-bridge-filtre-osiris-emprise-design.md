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

- **Détection** : à la connexion, `to_regclass` + `has_table_privilege` sur
  la vue, puis lecture si elle est lisible. Vue absente, illisible ou lecture
  en échec : bascule **masquée**, aucun message, aucune couche touchée
  (comportement 2.4.1). Hors connexion : idem.
- **Couche concernée** : fournisseur `postgres`, source `osiris.<une des 7>`,
  quel que soit son groupe ou son nom, **et** champ `operator_codes` présent
  dans ses champs (test couche par couche, sans requête).
- **État** : propriété de projet `bridge/osiris_footprint_filter` (`"1"`,
  absente ou `"0"` = désactivé). Marque de couche
  `constructel_bridge/osiris_filter` = texte exact du filtre posé par le Bridge.
- **Filtre utilisateur** : une couche dont le filtre n'est pas celui de la
  marque n'est jamais modifiée ni vidée ; elle est citée dans le message. Une
  marque dont le filtre a été retouché à la main est abandonnée (le filtre
  devient celui de la personne).
- **Couche en édition** : `setSubsetString` refusé par QGIS ; la couche est
  sautée et citée, aucune exception.
- **Réapplication** : clic sur la bascule ; ouverture d'un projet ; connexion
  (vue lue) ; fin d'un chargement depuis l'accueil (les opérateurs du projet
  ont pu changer) ; couche OSIRIS ajoutée (navigateur, chargement). L'ajout de
  couche ne fait que **poser** le filtre, jamais le retirer.
- **Jamais bloquant** : toute erreur est journalisée ; projet et couches
  s'ouvrent comme avant.

## 5. Interface

Action à cocher « Filtrer OSIRIS sur l'emprise du projet » dans le menu
déroulant du bouton Constructel Bridge et dans Base de données › Constructel
Bridge, après « Accueil · charger les couches ». Grisée, son libellé porte la
raison (projet sans opérateur, opérateurs sans emprise) : lisible sans
survol, y compris dans le menu Base de données. Libellés FR / EN / PT.

Raison de l'emplacement : geste de travail sur la carte, sans ouvrir la
fenêtre d'accueil ; le menu existe dans QGIS 3.28 à 4.x ; il n'est pas dans le
dock Ressources (que la 2.4.2 remanie).

## 6. Hors périmètre

- Filtre par périmètre MRO du login (décision 5).
- Toute requête spatiale côté Bridge.
- QField : le filtre est enregistré dans la source de la couche du projet ;
  sa prise en compte par QField est à recetter.
