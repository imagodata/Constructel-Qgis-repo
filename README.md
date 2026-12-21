# Dépôt QGIS Privé - Constructel

Dépôt privé de plugins QGIS et de ressources partagées, accessible **uniquement depuis le réseau interne Constructel**.

## Informations réseau

| Paramètre | Valeur |
|---|---|
| **Serveur** | `192.168.160.31` (wyre) |
| **Réseau autorisé** | `192.168.160.0/24` |
| **Port** | `9080` |
| **URL Plugin Repo** | `http://192.168.160.31:9080/plugin-repo/plugins.xml` |
| **URL Resource Sharing (HTTP/ZIP)** | `http://192.168.160.31:9080/resource-repo/` |
| **URL Resource Sharing (git push/pull)** | `http://192.168.160.31:9082/` |

> Si un DNS interne est configuré, remplacez l'IP par `gis-server.constructel.lan`.

## Structure

```
qgis_repo/
├── plugin-repo/                 # Dépôt de plugins QGIS
│   ├── plugins.xml              # Généré automatiquement
│   └── packages/                # Fichiers ZIP des plugins
├── resource-repo/               # Dépôt QGIS Resource Sharing
│   ├── metadata.ini             # Registre des collections
│   └── collections/
│       └── constructel_sketches/  # Collection Constructel
│           ├── symbol/          # Symboles XML
│           ├── svg/             # Fichiers SVG
│           ├── style/           # Styles QML
│           ├── image/           # Images raster
│           ├── processing/      # Scripts Processing
│           ├── models/          # Modèles Processing (.model3)
│           └── preview/         # Aperçus
├── scripts/                     # Scripts d'administration
├── serve.py                     # Serveur HTTP (filtrage IP intégré)
└── nginx.conf                   # Config Nginx (production)
```

## Sécurité réseau

L'accès est restreint au réseau Constructel `192.168.160.0/24` :
- **serve.py** : filtrage IP applicatif (403 Forbidden pour les IP hors réseau)
- **nginx.conf** : directives `allow`/`deny` au niveau du serveur web

Pour ajouter d'autres sous-réseaux Constructel :
```bash
# serve.py
python3 serve.py --allowed-networks 192.168.160.0/24 10.10.0.0/16

# nginx.conf : ajouter une ligne "allow X.X.X.X/XX;" avant "deny all;"
```

## Démarrage rapide

### 1. Ajouter un plugin au dépôt

```bash
./scripts/add_plugin.sh /chemin/vers/MonPlugin.1.0.zip --base-url http://192.168.160.31:8080

# Ou manuellement :
cp MonPlugin.1.0.zip plugin-repo/packages/
python3 scripts/update_plugin_repo.py --base-url http://192.168.160.31:8080
```

### 2. Ajouter des ressources partagées (côté serveur)

1. Placez vos fichiers dans `resource-repo/collections/<nom_collection>/` (symbol/, svg/, style/, etc.)
2. Ajoutez la collection dans `resource-repo/metadata.ini`
3. Générez les ZIPs :
   ```bash
   ./scripts/build_resource_zips.sh
   ```

### 3. Publier une collection depuis un poste utilisateur (git push)

Le dépôt `resource-repo.git` (bare) est exposé sur le port **9082** en
smart HTTP : tout poste du réseau interne peut `clone` / `pull` / `push`.

**Bootstrap unique (à exécuter une fois sur le serveur) :**
```bash
./scripts/sync_bare_from_worktree.sh
```
Aligne le bare repo sur le contenu actuel de `resource-repo/` et crée
`resource-repo/.sync-enabled` pour activer la synchro automatique via
le hook `post-receive`.

**Ensuite, depuis n'importe quel poste interne :**

Option A — via le plugin [FilterMate](https://github.com/imagodata/filter_mate)
(extension `favorites_sharing`) : bouton *Publish to Resource Sharing*
dans le gestionnaire de favoris. Le plugin écrit dans le clone local ;
il reste à faire `git push` dans ce clone.

Option B — via le helper shell fourni :
```bash
./scripts/publish_collection.sh /chemin/local/ma_collection nom_collection
```
Ce script clone le bare repo, copie `/chemin/local/ma_collection/`
sous `collections/nom_collection/`, commite et pousse. Le serveur
régénère automatiquement les ZIPs via le hook `post-receive`.

Option C — git à la main :
```bash
git clone http://192.168.160.31:9082/ resource-repo
cd resource-repo
# ... éditer collections/... ...
git add -A && git commit -m "update" && git push
```

> **Note :** `metadata.ini` doit être mis à jour manuellement pour
> référencer les nouvelles collections — le hook ne le fait pas
> automatiquement.

### 4. Lancer le serveur

**Développement / petite équipe :**
```bash
python3 serve.py --port 8080
```

**Production (Nginx) :**
```bash
sudo cp nginx.conf /etc/nginx/sites-available/qgis-repo
sudo ln -s /etc/nginx/sites-available/qgis-repo /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

Pour activer le push git en production, installer `fcgiwrap` :
```bash
sudo apt install fcgiwrap
sudo systemctl enable --now fcgiwrap
# Le block `server { listen 9082; ... }` de nginx.conf fait le reste.
```

**Service systemd (démarrage automatique) :**
```bash
sudo cp qgis-repo.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now qgis-repo
```

## Configuration côté QGIS (pour les utilisateurs)

### Dépôt de plugins

1. QGIS > Extensions > Installer/Gérer les extensions > **Paramètres**
2. Cliquer **Ajouter...** sous "Dépôts d'extensions"
3. Nom : `Plugins Constructel`
4. URL : `http://192.168.160.31:9080/plugin-repo/plugins.xml`

### Extensions recommandées par Bridge

Le catalogue du Check-in et du Diagnostic dépend de la version de QGIS.
Sous QGIS 4, **GeoCoding** remplace Nominatim Locator Filter et **Street View**
remplace StreetView Pro. FilterMate, QField Sync et Plugin Reloader restent
proposés. Sous QGIS 3, le catalogue existant est conservé.

Compatibilité déclarée par le dépôt officiel, vérifiée le 11/12/2026 :
[GeoCoding 2.20](https://plugins.qgis.org/plugins/GeoCoding/) et
[Street View 4.4](https://plugins.qgis.org/plugins/StreetView/) acceptent QGIS
jusqu'à 4.99. [Resource Sharing 1.2.0](https://plugins.qgis.org/plugins/qgis_resource_sharing/)
reste limité à QGIS 3.99 ; il n'est plus proposé ni configuré sous QGIS 4.

Les collections Processing sont disponibles dans **Bridge > Ressources
Constructel**. Le Bridge charge les styles des couches FTTH depuis la base.
Cela ne remplace pas tout Resource Sharing : les collections SVG, QML et
modèles de mise en page doivent être importées manuellement sous QGIS 4.
Les anciennes extensions installées ne sont pas supprimées automatiquement.

### Publication de scripts par les utilisateurs : suspendue (Bridge 2.5.4)

Depuis la revue sécurité IT du 21/12/2026, les postes ne publient plus de
scripts ni de modèles Processing et ne les partagent plus. Le Bridge 2.5.4
masque les entrées de publication derrière l'interrupteur
`PUBLICATION_SUSPENDUE` (`plugin-repo/packages/constructel_bridge/bridge_publication.py`).
La base Farois retire les mêmes droits (migration 670) : une version plus
ancienne qui afficherait encore un menu reçoit un refus. Restent possibles :
lancer les ressources approuvées, la boîte de confiance, supprimer ses propres
ressources, les retirer d'une collection, retirer des membres, quitter ou
supprimer une collection. Les scripts validés sont distribués par l'IT.

### Resource Sharing (QGIS 3)

1. Installer le plugin **QGIS Resource Sharing** depuis le dépôt officiel
2. Extensions > Resource Sharing > **Open Resource Sharing**
3. Onglet **Settings** > **Add Repository**
4. Nom : `Ressources Constructel`
5. URL : `http://192.168.160.31:9080/resource-repo/`

## Format du catalogue (Bridge)

Le panneau Ressources de Constructel Bridge lit ce même catalogue. Le format
reste compatible avec Resource Sharing (`metadata.ini` + `collections/<id>.zip`).
Trois clés s'ajoutent aux sections de `metadata.ini` :

| Clé | Obligatoire | Contenu |
|---|---|---|
| `version` | pour une collection Processing | `X.Y.Z` |
| `sha256` | pour une collection Processing | empreinte du contenu (ci-dessous) |
| `projets` | non | codes de projets métier séparés par des virgules (ex. `GOFIBER`). Filtre d'affichage seulement : les droits restent dans la base |

Une collection Processing est une collection dont la liste autorisée
(`ALLOWLISTS` dans `resource-repo/package_collection.py`) contient un
`processing/*.py` ou un `models/*.model3`.

**Empreinte `sha256`** : on prend les chemins relatifs des fichiers de la
collection, en notation POSIX, triés. Pour chaque fichier, on ajoute au
condensat SHA-256, dans cet ordre : le chemin en UTF-8, un octet `\0`, la
taille en octets écrite en décimal, un octet `\0`, puis les octets du fichier.
L'empreinte est la valeur hexadécimale du condensat. Elle porte sur le contenu
et non sur le zip, que le hook post-receive reconstruit à chaque push avec
d'autres horodatages. Le Bridge la recalcule sur le contenu du zip téléchargé.

Après toute modification d'une collection Processing :

```bash
cd resource-repo
python3 package_collection.py --update-sha <collection>   # réécrit sha256= et vérifie
python3 -m pytest -q tests                                # cliquets du catalogue
```

Un fichier ajouté dans une collection doit aussi être ajouté à sa liste
autorisée. Sinon le serveur l'embarque dans le zip et l'empreinte ne
correspond plus : le cliquet `test_fichier_hors_liste_autorisee_signale`
échoue.

## Variables d'environnement

| Variable | Description | Défaut |
|----------|-------------|--------|
| `QGIS_REPO_BASE_URL` | URL de base du serveur | `http://192.168.160.31:8080` |


### Permissions Farois (migrations 667 et 668)

Farois > Administration > Plugins QGIS permet de regler, par role, l’acces
au plugin Farois, la lecture de l’historique, l’annulation de ses propres
changements et l’annulation des autres utilisateurs selon les permissions API.
Les droits ne donnent aucun scope operateur, MRO ou POP supplementaire.

Le plugin Farois 2.5.3 lit l’identite PostgreSQL verifiee a la connexion.
Avec 667, un compte commun sans identite nominative ou un role desactive
ne peut pas connecter le plugin. Sur un ancien serveur sans 667, le
comportement de connexion precedent est conserve.

Historique 0.3.5 synchronise sa session humaine Farois avec la connexion
nominative Bridge, sans nouvelle saisie et avec identités PostgreSQL/API
comparées. Les permissions `/history/permissions` autorisent les changements
des autres ; 668 permet de les déléguer aux rôles humains prévus. Aucun droit
métier ou scope n’est ajouté ; FORCE reste réservé à ADMIN. Une déconnexion
ou un changement de compte Bridge invalide l’ancien accès. Sans Bridge,
la connexion Farois autonome reste disponible. Les annulations propres par
PostgreSQL conservent leurs contrôles et aucune ancienne API n’est un repli.

Les changements de droits sont revus par le serveur a chaque annulation ;
les boutons affiches avant une revocation peuvent devenir caducs et la
requete sera refusee. Reconnecter Farois ou actualiser l’historique permet
de mettre a jour l’affichage. Les ZIP doivent etre installes sur les postes ;
la creation de ces archives ne les publie pas dans le depot QGIS.
