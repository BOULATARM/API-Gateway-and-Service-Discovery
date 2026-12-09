# LAB 4 — Producer Kafka Catalog

## Périmètre et dépendances

Implémentation du 25 novembre 2026 : Catalog produit ProductCreated, ProductUpdated
et ProductDeleted. Analytics n'est pas développé. REST, JWT, CORS, modèle Product,
schéma et données SQLite originales restent inchangés.

Le starter org.springframework.boot:spring-boot-starter-kafka est ajouté sans
version : le BOM Boot 4.1.2 résout Spring Kafka 4.1.2 et kafka-clients 4.2.2.
Java cible : 17. Le test d'intégration utilise le broker Docker Apache Kafka 4.4.0.
La différence de numéro client/broker est volontaire, sans surcharge du BOM.

## Kafka existant : démarrage et lecture

Depuis la racine MSOA-E-Commerce-Catalog-GitHub :

```powershell
docker compose -f kafka/compose.yaml up -d
docker ps --filter name=msoa-kafka
docker exec msoa-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic catalog-events
docker exec msoa-kafka /opt/kafka/bin/kafka-get-offsets.sh --bootstrap-server localhost:9092 --topic catalog-events --time earliest
docker exec msoa-kafka /opt/kafka/bin/kafka-get-offsets.sh --bootstrap-server localhost:9092 --topic catalog-events --time latest
```

Le compose existant n'est pas modifié. Volume kafka_kafka-data ; montage
/tmp/kraft-combined-logs ; KRaft ; bootstrap localhost:9092 ; topic existant
catalog-events (une partition, réplication 1). La création automatique est
désactivée côté broker et le Producer n'ajoute aucun bean NewTopic.
Ne pas utiliser docker compose down -v, ni supprimer/recréer le topic historique.

### Permissions : incident historique et correction

Le volume a nécessité un propriétaire UID:GID 1000:1000. La correction ne fait
pas partie du démarrage normal et n'est pas exécutée par le code ou les tests.
Si le conteneur reste actif et que l'erreur de permission est confirmée :

```powershell
# Réparation explicite uniquement, pas une commande à rejouer systématiquement.
docker exec --user 0 msoa-kafka chown -R 1000:1000 /tmp/kraft-combined-logs
```

Si le conteneur ne démarre plus, intervention contrôlée sur le même volume :
arrêter Kafka, puis depuis le dossier kafka exécuter le conteneur ponctuel
ci-dessous avant de redémarrer. Il ne faut ni recréer le volume ni effacer les logs.

```powershell
# Depuis kafka/, seulement après diagnostic et arrêt contrôlé de Kafka.
docker compose run --rm --no-deps --user 0 --entrypoint /bin/sh kafka -c 'chown -R 1000:1000 /tmp/kraft-combined-logs'
docker compose up -d
```

### Rétention et réseau

Le compose configure KAFKA_LOG_RETENTION_HOURS=168 (sept jours), sauf éventuelle
surcharge du topic. La suppression dépend aussi des segments et du nettoyage Kafka :
ce n'est pas une archive illimitée et les messages ne disparaissent pas tous à un
instant précis. Le volume persistant ne contourne pas la rétention.

Un seul broker et un facteur de réplication 1 ne fournissent pas de haute
disponibilité ; acks=all ne crée pas de copie supplémentaire.
L'adresse annoncée localhost:9092 convient à Catalog sur Windows. Un futur
Analytics conteneurisé demandera un listener interne adapté ; rien n'est changé ici.

## Configuration Producer

application.properties conserve toutes les propriétés historiques et ajoute :

| Paramètre | Valeur |
|---|---|
| bootstrap | KAFKA_BOOTSTRAP_SERVERS, défaut localhost:9092 |
| topic applicatif | CATALOG_EVENTS_TOPIC, défaut catalog-events |
| clé | aggregateId, StringSerializer |
| valeur | ProductEvent, JacksonJsonSerializer (Jackson 3) |
| type headers Java | désactivés ; contrat indépendant des packages Java |
| acks / idempotence | all / true |
| max.in.flight.requests.per.connection | 5 |
| buffer.memory | 16 MiB |
| max.block.ms | 1000 |
| request.timeout.ms / delivery.timeout.ms | 5000 / 10000 |
| linger.ms | 5 |
| KafkaAdmin auto-create | false |
| exécuteur | 1 worker, 128 tâches en attente, rejet explicite |

Pas de transaction Kafka ni de transaction-id-prefix : le transactionManager
utilisé par ProductService reste le gestionnaire JDBC auto-configuré par Boot.

## Contrat JSON version 1

Exemple fictif, non ajouté au topic historique :

```json
{
  "schemaVersion": 1,
  "eventId": "0ecfa217-99cc-4e12-8c18-1a8c449391c6",
  "eventType": "ProductCreated",
  "occurredAt": "2026-11-25T14:30:00Z",
  "source": "catalog-service",
  "aggregateType": "Product",
  "aggregateId": "42",
  "data": {
    "before": null,
    "after": {
      "id": 42,
      "name": "Clavier",
      "category": "Accessories",
      "price": 49.9,
      "image": "",
      "description": ""
    }
  }
}
```

eventId est un UUID d'occurrence métier ; occurredAt une date UTC ISO 8601 créée
pendant l'opération, pas un numéro de séquence ni un horodatage exact du commit.
Les snapshots sont immuables et ne réutilisent pas le DTO REST comme contrat de message.
Prix numérique sans devise inventée ; aucun JWT ou secret dans le message.

| Type | before | after |
|---|---|---|
| ProductCreated | null | produit réellement retourné par INSERT RETURNING |
| ProductUpdated | état avant UPDATE | produit relu après UPDATE |
| ProductDeleted | état lu avant DELETE | null |

Les six champs du snapshot sont id/name/category/price/image/description.
Une future évolution incompatible nécessite une nouvelle version du contrat.
Les cinq événements fictifs historiques ne sont pas réécrits pour leur imposer ce format.

## Transaction, asynchronisme et erreurs

Les trois écritures ProductService utilisent @Transactional avec le gestionnaire
JDBC nommé transactionManager. Le produit et l'événement applicatif sont construits
dans la transaction. ProductEventListener s'exécute uniquement AFTER_COMMIT, sans
fallback hors transaction. Aucun événement Kafka pour GET, validation refusée,
401/403, produit absent, erreur SQL, rollback ou commit échoué.

Après commit, le listener délègue au Publisher, qui soumet le send Kafka à un
exécuteur borné. Aucun send bloquant n'est exécuté sur le thread HTTP, même si la
file est pleine : la politique est le rejet, pas CallerRunsPolicy.
Les callbacks CompletableFuture traitent accusés et erreurs ; les exceptions
immédiates et rejets sont aussi capturés. Le listener contient une seconde
frontière défensive pour préserver les statuts CRUD après commit.

Logs : catalog_event_sent (eventId/type/aggregateId/topic/partition/offset),
catalog_event_failed (étape send-immediate/send-async/executor-rejected) et
catalog_event_dispatch_failed. Pas de payload complet ni de token journalisé.
Le bean expose statistics() : accepted, succeeded, failed, rejected. accepted
compte les soumissions tentées, y compris celles rejetées ; rejected est un
sous-ensemble de failed. Compteurs volatils remis à zéro au redémarrage.
Ce n'est pas un endpoint REST ou un stockage d'audit durable.

La file de tâches, le buffer Kafka et les délais sont bornés. L'arrêt attend les
tâches pendant un temps limité, sans garantir la vidange lors d'un arrêt brutal.
Les erreurs attendues dans les tests négatifs sont journalisées en ERROR ; il faut
lire le résultat Surefire pour distinguer une panne simulée d'un test échoué.

## Garantie réelle : best effort après commit, sans Outbox

SQLite est la source de vérité du CRUD. Un échec Kafka après commit ne transforme
pas un POST 201, PUT 200 ou DELETE 204 en faux échec REST. Il est journalisé.
Il n'y a pas de retry applicatif durable ou de relecture d'une file persistante.
Les retries internes Kafka restent limités par delivery.timeout.ms.

Fenêtres restantes : arrêt entre commit et soumission, perte de la mémoire,
saturation, panne Kafka au-delà des délais. Un événement peut être perdu.
Une réémission applicative peut créer un doublon malgré l'idempotence du Producer.
Un futur consommateur doit dédupliquer par eventId et valider ses offsets après
la persistance de sa projection. Aucun mécanisme « exactly once SQLite + Kafka »
n'est revendiqué. Une Outbox demanderait une nouvelle table et une étape autorisée.

La clé garantit le partitionnement, pas l'ordre de commit de requêtes concurrentes.
La partition actuelle ordonne les messages reçus ; occurredAt n'est pas une version
de produit. INTEGER PRIMARY KEY peut réutiliser un ID. L'historique ne contient
pas automatiquement les créations des produits antérieurs à cette intégration.
Il ne suffit donc pas, seul, à reconstruire le catalogue initial ou un stock.

## Tests automatisés et ressources isolées

Le 25 novembre 2026 : compilation et résolution Maven réussies. Une première suite
complète a exécuté 55 tests, zéro échec/erreur/ignoré ; les tests supplémentaires
de rollback UPDATE/DELETE et le résultat final sont consignés dans TESTING.md.

Réutiliser le lanceur isolé de TESTING.md pour les variables de test : clé
éphémère dédiée à MSOA_JWT_SECRET et CATALOG_SECURITY_TEST_SECRET, datasource
mémoire pour le contexte historique, issuer/audience vides et role explicite.
Ne pas exécuter les tests avec le secret réel du service.

Pour activer le test d'intégration réel, ajouter aux arguments Maven :

```text
-Dcatalog.kafka.integration.bootstrap=localhost:9092
```

Sans cette propriété, seul le test d'intégration réel est ignoré. Le broker doit
être démarré. Il crée un topic unique catalog-producer-it-<UUID>, une partition,
réplication 1 et rétention des messages d'une heure. Les trois événements viennent
du vrai service transactionnel, de l'auto-configuration Boot et du vrai Producer.
Un rollback préalable ne doit rien envoyer. Le consommateur de test utilise une
assignation directe, sans commit d'offsets du groupe historique.

La base d'intégration est un fichier sous le répertoire temporaire OS, jamais
data/catalog.db. Les autres tests SQLite utilisent @TempDir. Aucun test n'écrit
dans catalog-events ou une base du frontend. Aucun topic/conteneur/volume
existant n'est supprimé. Le topic de test est laissé en place et son nom est
affiché dans les rapports ; la rétention enlève ses messages, pas le topic.

## Vérification manuelle sans toucher à la base originale

Privilégier le test d'intégration précédent : il ne nécessite aucun JWT ADMIN réel.
Pour vérifier aussi le parcours HTTP, lancer une instance temporaire distincte.

Depuis la racine du dépôt :

```powershell
$manualTopic = 'catalog-producer-manual-' + [Guid]::NewGuid().ToString()
docker exec msoa-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --topic $manualTopic --partitions 1 --replication-factor 1 --config retention.ms=3600000
Write-Host "Topic manuel : $manualTopic"
Set-Location catalog-service
$manualDb = Join-Path ([System.IO.Path]::GetTempPath()) ('catalog-manual-' + [Guid]::NewGuid().ToString() + '.db')
[System.IO.File]::Copy((Join-Path (Get-Location).Path 'data/demo/catalog-demo.db'), $manualDb, $false)
if (Get-NetTCPConnection -State Listen -LocalPort 18082 -ErrorAction SilentlyContinue) { throw 'Port de test 18082 deja occupe' }
$env:SPRING_DATASOURCE_URL = 'jdbc:sqlite:' + $manualDb.Replace('\', '/')
$env:SERVER_PORT = '18082'
$env:CATALOG_EVENTS_TOPIC = $manualTopic
$secretInput = Read-Host 'Cle Base64 convenue avec Auth' -AsSecureString
$env:MSOA_JWT_SECRET = [System.Net.NetworkCredential]::new('', $secretInput).Password
.\mvnw.cmd spring-boot:run
```

Dans un autre terminal, copier le nom du topic affiché et observer ses messages :

```powershell
docker exec -it msoa-kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic '<topic-manuel-affiche>' --from-beginning --property print.key=true
```

Dans un troisième terminal, utiliser un JWT ADMIN valide obtenu par le mécanisme
réel convenu, jamais généré dans React ou contourné. Vérifier que l'instance 18082
est bien celle lancée avec la base temporaire avant les écritures :

```powershell
$tokenInput = Read-Host 'JWT ADMIN valide' -AsSecureString
$headers = @{ Authorization = 'Bearer ' + [System.Net.NetworkCredential]::new('', $tokenInput).Password }
$body = @{ name='LAB4 manuel'; category='Accessories'; price=49.9; image=''; description='Base temporaire uniquement' } | ConvertTo-Json
$p = Invoke-RestMethod -Method Post -Uri 'http://localhost:18082/products' -Headers $headers -ContentType 'application/json' -Body $body
$body2 = @{ name='LAB4 modifie'; category='Accessories'; price=59.9; image=''; description='Base temporaire uniquement' } | ConvertTo-Json
Invoke-RestMethod -Method Put -Uri "http://localhost:18082/products/$($p.id)" -Headers $headers -ContentType 'application/json' -Body $body2
Invoke-WebRequest -Method Delete -Uri "http://localhost:18082/products/$($p.id)" -Headers $headers
```

Attendre 201/200/204 et trois événements avec la même clé produit. Une lecture GET
ou une requête refusée ne doit rien ajouter. Ces commandes sont une procédure
proposée, pas une exécution sur la base réelle pendant cette phase. Arrêter l'instance
temporaire avec Ctrl+C et fermer les terminaux contenant les variables de session.
Ne pas recopier la base temporaire sur l'original ni supprimer le topic historique.
