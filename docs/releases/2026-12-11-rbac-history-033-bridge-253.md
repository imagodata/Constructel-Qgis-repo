# Farois 2.5.3 et Historique 0.3.3

État : **publiée sur le dépôt VPS le 11 décembre 2026 à 09:34:26 UTC
(10:34:26 à Paris)**, après validation du backend Farois et de la migration 667.
Les contrôles HTTP du **11 décembre à 09:35:14 UTC** confirment les versions
Farois **2.5.3** et Historique **0.3.3**, avec les empreintes des archives validées.
La publication a été exécutée sous le verrou de déploiement, sans redémarrage
de service. Les anciens ZIP sont conservés à l'identique.

Source des archives : `7346b60`, qui intègre `origin/main` `1eef677` et conserve
les extensions recommandées adaptées à QGIS 4 de la version Farois 2.5.2.
La PR [#68](https://github.com/imagodata/Constructel-Qgis-repo/pull/68) est
fusionnée dans `main` au commit `8eaf8e53e333c436e82fe71c199b1a5d1f44ea0e`.
La 2.5.3 ajoute le contrôle des droits du plugin par rôle (migration 667).

Historique 0.3.3 ajoute la recherche serveur par utilisateur, provenance et
champ, des pages stables chargées en tâche de fond et une fenêtre mémoire de
2 000 lignes par défaut. L'annulation vise la ligne d'historique choisie dans
les trois périmètres, y compris les listes sans sélection cartographique.
La sélection QGIS devenue vide ne provoque plus `StopIteration`.

La comparaison avec le **0.3.2 réellement servi** a identifié une divergence
fonctionnelle : son adaptateur de session Bridge était absent de notre branche.
Il est conservé dans la 0.3.3 : le login et le TLS du Bridge actif priment sur
les anciens paramètres d'un projet partagé ; la capture se fait sur GUI,
le worker possède sa connexion et ne consulte pas QGIS. Une reconnexion,
déconnexion ou disparition du Bridge invalide résultats et anciennes connexions.
Le mode administrateur est désormais réservé aux ADMIN autorisés par l'API ;
MANAGER n'obtient plus le droit d'annuler les changements des autres.
`experimental=False` conserve la distribution normale du 0.3.2 publié.

## Validation

- Historique : **456 réussis, 6 ignorés explicitement** (PostgreSQL opt-in).
  Les six tests PostgreSQL 17 avaient réussi avant le portage de connexion ;
  le code SQL de pagination n'a pas changé depuis cette recette. Le conteneur
  jetable ayant été supprimé, cette recette n'est pas présentée comme rejouée.
- PyQt5 réel / Qt 5.15.14, objets QGIS simulés : sélection vide, listes sans
  sélection cartographique, ajout/éviction des pages, réponses tardives,
  identité/authcfg changée, session Bridge changée, worker indépendant.
- Bridge : **2 748 réussis, 17 ignorés** dans la suite complète ; les 16 tests
  QtXml ignorés faute de chemin PyQt ont ensuite réussi séparément. Le test
  PostgreSQL direct restant est opt-in et n'a pas été demandé.
- Ruff E/F Historique et `git diff --check` réussis. Revue Beta : aucun bloqueur
  après ajout des annotations différées pour Python 3.9 / QGIS 3.28.
- Aucune recette native Windows QGIS 4.2.3 n'a été exécutée dans cette session.

La suite Bridge doit tourner sans fichier `credentials.json` préexistant pour
ses anciennes fixtures, avec restauration garantie dans un `finally` ; sinon
certains tests comparent la configuration publique réelle à leur hôte fictif.
Le ZIP candidat est construit séparément et vérifié après restauration.

## Archives et catalogue

| Fichier | Octets | SHA-256 |
| --- | ---: | --- |
| `constructel_bridge.2.5.3.zip` | 585651 | `ba80e7782b39e78c1434ef29e135d9383a9f35b589623f1f9b8a6b4ee0178dd6` |
| `farois_audit_rollback.0.3.3.zip` | 62035 | `7776e4d133b074d00409ffbd4d2024a041c44b11d0c59f14c678ab16bd747f41` |

La configuration publique et les certificats publics du Bridge correspondent
exactement au paquet 2.5.2 servi. Aucun login partagé, mot de passe, clé privée
ni configuration de fixture n'est embarqué. L'ancienne candidate locale
2.5.2 reste intacte ; elle n'est pas publiée.

Les nouveaux noms sont versionnés ; QGIS conserve l'identifiant du plugin avant
le premier point. Le paquet servi `constructel_bridge.zip` de la version 2.5.2
et les anciens paquets Historique restent inchangés. Le catalogue remplace
uniquement l'entrée Bridge et ajoute l'entrée Historique 0.3.3 ; toutes les
autres entrées sont comparées à l'existant. Aucun générateur global de catalogue,
`git pull`, reset ou redémarrage de service n'est utilisé sur le VPS.

- Dépôt servi : `/home/sdadmin/projects/qgis_repo/plugin-repo`.
- HTTP : `http://192.168.160.31:9080/plugin-repo/plugins.xml`.
- Staging privé : `/tmp/farois-plugins-release-20261211-7346b60/` sur le poste
  et le VPS (`manifest.json`, `deploy.py`, `catalogue-before.xml`, nouveaux assets).
- Catalogue avant : `7597420fb0c3ec5d28d1fbc6d4b18332e7505baf145483f4d6ce00eefd38d15d`.
- Catalogue publié : `85cc643dba222fd0eb0f9a80c6fdb99a9a5709b1192cfbfa3abfe67a8bbcfd86`.
- ZIP Bridge 2.5.2 servi et gardé : `28d60d755cb0f4e7aa3f9c75284bb0a92101aa06d2b38a307cc30055b455ae7f`.
- ZIP Historique 0.3.2 servi et gardé : `71bd0bc4b52b378c0e9c1eda917c4f8032d374128f66138148442b691ed9f2ff`.

## Preuves de publication et retour arrière

Le dry-run a réussi avant publication, sans mutation du dépôt servi :

```bash
ssh -i /home/simon/.ssh/id_ed25519 sdadmin@192.168.160.31 \
  python3 /tmp/farois-plugins-release-20261211-7346b60/deploy.py
```

Après GO backend 667, la publication a été exécutée avec cette commande :

```bash
ssh -i /home/simon/.ssh/id_ed25519 sdadmin@192.168.160.31 \
  flock -n /tmp/farois-production-deployment.lock \
  python3 /tmp/farois-plugins-release-20261211-7346b60/deploy.py --publish
```

Le script a revérifié les empreintes, installé les nouveaux assets versionnés,
contrôlé leurs octets par HTTP, puis remplacé atomiquement le catalogue après
une dernière vérification de concurrence. HTTP 200, versions dans le catalogue
et les métadonnées ZIP, `experimental=False`, `supportsQt6=True` et empreintes
sont vérifiés. Les autres entrées du catalogue et les anciens ZIP sont conservés.

Sauvegarde initiale : `/tmp/farois-plugins-rollback-20261211T093426Z/`.
Une copie autonome persistante a été créée et ses empreintes vérifiées dans :

```text
/home/sdadmin/releases/history667-afee28cfa-20261211-r1/qgis-publication-20261211T093426Z/
```

Ce nouveau sous-dossier conserve `manifest.json`, `candidate-manifest.json`,
`publication-receipt.json`, `http-verification.json`, `plugins-published.xml`,
`deploy.py`, les nouveaux assets dans `plugin-repo/` et la sauvegarde dans
`rollback/` (ancien catalogue, ZIP Bridge 2.5.2, manifeste et reçu).
Aucune copie précédente de la release n'a été remplacée.

Retour arrière depuis cette copie persistante, sans dépendance au staging
temporaire (commande préparée, non exécutée) :

```bash
ssh -i /home/simon/.ssh/id_ed25519 sdadmin@192.168.160.31 \
  flock -n /tmp/farois-production-deployment.lock \
  python3 /home/sdadmin/releases/history667-afee28cfa-20261211-r1/qgis-publication-20261211T093426Z/deploy.py \
  --rollback /home/sdadmin/releases/history667-afee28cfa-20261211-r1/qgis-publication-20261211T093426Z/rollback
```

Le script exige que le catalogue corresponde encore à celui de cette
publication, restaure atomiquement l'ancien catalogue puis contrôle HTTP et
l'ancien ZIP. Les nouveaux ZIP versionnés peuvent rester présents sans être
référencés. Si une publication concurrente a changé le catalogue, le script
refuse de l'écraser et exige une récupération ciblée. Le backend et sa migration
ont leur procédure de rollback séparée, pilotée par le coordinateur Farois.
