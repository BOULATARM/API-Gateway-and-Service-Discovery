# Commandes reproductibles — Catalog uniquement

Toutes les commandes partent de la racine du dépôt collectif, sous PowerShell.
Remplacer les chemins d'installation, jamais les règles métier ou de sécurité.
Kafka doit être provisionné et accessible ; ne pas recréer ses topics historiques.

## Environnement et test complet isolé

```powershell
git status --short
git branch --show-current
Get-NetTCPConnection -State Listen | Where-Object LocalPort -in 8080,8088,8082,9192,9092
python -m venv .venv # seulement si absent
.\.venv\Scripts\python.exe -m pip install -r api-gateway/requirements.txt
.\.venv\Scripts\python.exe -m pip check
$env:JAVA_HOME = '<installation-JDK-17>'
& "$env:JAVA_HOME\bin\java.exe" -version
docker ps --filter name=msoa-kafka
# Seulement si le conteneur existant est arrêté et son démarrage est autorisé :
docker start msoa-kafka
.\.venv\Scripts\python.exe -B services/catalog-service/docs/LAB5-CATALOG/run_maven.py
.\.venv\Scripts\python.exe -B services/catalog-service/docs/LAB5-CATALOG/verify_integration.py --gateway-port 8088
```

`run_maven.py` lance réellement clean package et les 57 tests, opt-in Kafka activé,
avec clé éphémère uniquement dans l'environnement enfant, SQLite mémoire pour le
contexte et bases temporaires propres aux tests. Aucun secret n'est affiché.
`verify_integration.py` refuse les ports occupés, démarre les programmes existants,
copie la démo en répertoire temporaire et teste 8082 → 9192. Il génère ses JWT de
test seulement en mémoire, dans cet environnement isolé. Il ne doit jamais être
utilisé comme outil de connexion à un service principal. Il arrête uniquement ses
propres enfants, même en cas d'échec. Il ne publie pas de succès CRUD HTTP : ses
POST Catalog sont refusés, les succès transactionnels sont couverts par Maven.
Les preuves générées sont remplacées lors d'une nouvelle exécution : les archiver
séparément avant de rejouer si nécessaire. Ne pas rejouer seulement pour une capture.
Sur Linux/macOS, run_maven.py est un lanceur Windows ; utiliser le même environnement
de test décrit dans ../TESTING.md et `./mvnw` (droit Git exécutable à provisionner).

## Démarrage manuel de développement

Dans le terminal Catalog, créer la base locale seulement si elle n'existe pas :

```powershell
Set-Location services/catalog-service
if (-not (Test-Path data/catalog.db)) { Copy-Item data/demo/catalog-demo.db data/catalog.db }
$catalogKey = Read-Host 'Cle partagee en Base64' -AsSecureString
$env:MSOA_JWT_SECRET = [System.Net.NetworkCredential]::new('', $catalogKey).Password
# Broker existant localhost:9092, topic existant catalog-events :
java -jar target/catalog-service-0.0.1-SNAPSHOT.jar
```

Ce démarrage concerne la base locale, pas la base temporaire de validation.
Ne pas tester des écritures de validation sur le topic historique. Pour changer
le port avant démarrage : `$env:SERVER_PORT='9192'`, après vérification qu'il est
libre, notamment vis-à-vis de Shipping. Ne pas arrêter un processus inconnu.
Retirer les variables du terminal après arrêt. Ne jamais enregistrer la clé.

Dans un autre terminal, depuis la racine collective :

```powershell
Set-Location api-gateway
..\.venv\Scripts\python.exe -B -m uvicorn main:app --host 127.0.0.1 --port 8088
```

Utiliser 8080 seulement lorsqu'il est libre et prévu collectivement. Aucun fichier
Gateway à modifier pour choisir le port de lancement.

Dans un troisième terminal, pendant que les deux services sont actifs :

```powershell
$gateway='http://127.0.0.1:8088'
Invoke-RestMethod "$gateway/registry/register" -Method Post -ContentType 'application/json' -Body '{"name":"catalog-service","address":"http://127.0.0.1:8082"}'
Invoke-RestMethod "$gateway/registry/services"
Invoke-RestMethod 'http://127.0.0.1:8082/products'
Invoke-RestMethod "$gateway/catalog/products"
Invoke-RestMethod "$gateway/catalog/products/1"
Invoke-RestMethod "$gateway/catalog/products?search=laptop&minPrice=0&sort=price&direction=desc"
```

Après arrêt de sa propre instance8082, l'appel Gateway doit donner503. Démarrer sa
propre instance9192, puis réinscrire le même nom avec l'adresse9192 et rappeler la
même URL publique `/catalog/products`. Aucun changement de Gateway/frontend.

## Préparation du prochain commit — commandes proposées, non exécutées

```powershell
git status --short
git diff --check
git add -- services/catalog-service
git update-index --chmod=+x services/catalog-service/mvnw
git diff --cached --name-status
git diff --cached --check
git diff --cached --stat
# Après validation explicite du contenu seulement :
git commit -m "feat: integrate Catalog service with existing LAB5 gateway"
git push -u origin codex/lab5-catalog-integration
```

Faire une PR vers main après coordination. Ne pas fusionner automatiquement Orders.
Les droits d'écriture GitHub ne sont pas vérifiés par cet audit.
