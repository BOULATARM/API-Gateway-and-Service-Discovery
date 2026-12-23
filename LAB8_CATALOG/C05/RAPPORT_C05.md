# LAB8 — C05 : Fiabilisation Kafka Catalog — Q13

23 décembre 2026 — **Verdict : VALIDÉ pour la contribution Catalog**, avec réserve explicite sur la cause historique non reproduite. Arrêt avant C06.

## Diagnostic et correction

Travail dans le worktree lab8-catalog-postgresql/API-Gateway-and-Service-Discovery, branche ayoub/lab8-catalog-postgresql ; modifications C04 conservées. Aucun changement partenaire, Analytics, CQRS ou Kubernetes.

Le broker LAB6 compatible avec Compose LAB8 est disponible. Ses listeners annoncés sont `INTERNAL://kafka:9092` sur son réseau Docker et `EXTERNAL://localhost:19100` pour Windows. Le listener externe a réellement fonctionné avec le client Kafka du projet. La création automatique des topics est désactivée ; chaque topic de recette a donc été créé explicitement avant le démarrage du Catalog de test. Le topic historique catalog-events existait et n'a été ni utilisé pour les essais ni modifié.

**Avant correction**, le test opt-in existant ProductEventIntegrationTest a été exécuté avec `max.block.ms=1000`, Producer froid, Kafka réel et SQLite temporaire : 3 événements attendus/consommés, BUILD SUCCESS. Le défaut historique n'est donc **pas naturellement reproduit**. La trace rapportée « Topic not present in metadata after 1000 ms » reste cohérente avec une fenêtre trop courte pour la découverte des métadonnées à froid ; elle ne démontre pas à elle seule une panne du broker ou une mauvaise adresse. Le test actuel n'a pas montré ces deux problèmes. Aucun broker historique n'a été interrompu et aucune panne artificielle n'a été présentée comme une reproduction historique.

Correction minimale : aucune modification du publisher, du listener ou des contrats ; ajustement des seuls paramètres de publication et passage des variables dans le Compose Catalog.

| Paramètre Producer | Avant | Après / variable |
|---|---:|---|
| max.block.ms | 1000 | 10000 — CATALOG_KAFKA_MAX_BLOCK_MS |
| request.timeout.ms | 5000 | 5000 — CATALOG_KAFKA_REQUEST_TIMEOUT_MS |
| delivery.timeout.ms | 10000 | 20000 — CATALOG_KAFKA_DELIVERY_TIMEOUT_MS |
| linger.ms | 5 | 5, inchangé |

Valeurs effectives vérifiées dans les Producers réels. `delivery.timeout.ms >= request.timeout.ms + linger.ms` : 20000 >= 5005. Le délai max.block borne notamment l'attente des métadonnées/buffer ; il est distinct du budget delivery et ne s'y additionne pas dans cette condition de configuration. Des overrides doivent respecter cette inégalité. La marge de 10 s reprend l'expérience LAB7 sans prétendre couvrir une indisponibilité illimitée.

`acks=all` (valeur effective -1), idempotence activée, max.in.flight=5 et retries effectif=2147483647 sont conservés et vérifiés. Les retries du client sont bornés par delivery.timeout.ms ; ils ne constituent pas une reprise applicative d'un événement refusé lors de l'attente initiale des métadonnées. Aucun retry manuel ni doublonnage par renvoi applicatif ajouté. La publication demeure asynchrone, avec executor 1 thread/file 128, compteurs succès/échec/rejet et journalisation existants.

## Recette réelle ciblée

**19 tests réussis, zéro échec/erreur, zéro ignoré, BUILD SUCCESS** avec Java 17 et Maven `test`, sans campagne historique complète ni nouveau packaging :

- ProductEventPublicationTest : 6 (acquittement, erreurs immédiates/asynchrones, rejet de file, frontière HTTP après commit).
- ProductServiceEventsTest : 7 (transactions/rollback/refus et événements sur SQLite temporaire).
- ProductEventContractTest : 3 (contrats JSON historiques).
- ProductEventIntegrationTest : 1, désormais activé, Kafka réel et SQLite temporaire : 3/3 événements.
- PostgresKafkaIntegrationTest : 2, PostgreSQL C02 réel et Kafka réel : trois démarrages puis scénario d'indisponibilité contrôlée.

Les trois démarrages sont trois serveurs/contextes Spring Boot indépendants, fermés puis recréés dans la JVM de test, chacun avec un nouveau Producer/ProducerFactory sans métadonnées réutilisées. Il ne s'agit pas de redémarrages des processus Catalog historiques. Le POST est déclenché dès le retour de SpringApplication.run, après ApplicationReadyEvent, sans préchauffage du Producer et sans temporisation volontaire.

| Démarrage | Ready → réponse POST puis premier événement consommé | Attendus | Consommés |
|---|---:|---:|---:|
| 1 | 719 ms | 3 | 3 |
| 2 | 151 ms | 3 | 3 |
| 3 | 160 ms | 3 | 3 |

Ces durées englobent HTTP/JDBC et la consommation ; elles ne sont pas un benchmark de latence pure Kafka. À chaque démarrage : Created effectivement consommé avant Update/Delete, ordre Created/Updated/Deleted vérifié sur une partition, clé=aggregateId, eventId UUID unique, occurredAt valide, source/aggregateType/schemaVersion et snapshots des six attributs comparés aux réponses REST. **9/9 événements PostgreSQL**, 9 identifiants d'événement distincts ; fenêtre supplémentaire de consommation de 1 s après chaque série pour détecter les messages inattendus. Aucun doublon ni perte inattendue observé dans cette fenêtre.

Trois créations sous transaction SQL annulée : aucune publication ; **24 requêtes REST refusées** (401/403/400/404 cumulés) : aucune publication supplémentaire. Compteurs finaux de chaque série : accepted=3, succeeded=3, failed=0, rejected=0. Les tests métier historiques complètent les cas d'erreur transactionnelle.

Scénario d'échec : un quatrième contexte utilise une socket locale réservée qui ne parle pas Kafka, sans couper le vrai broker. POST retourne 201 et la ligne PostgreSQL est réellement validée ; l'attente des métadonnées échoue après son budget, accepted=1/succeeded=0/failed=1/rejected=0. Zéro message consommé sur le topic isolé du scénario, comme attendu. La ligne de test est ensuite supprimée directement dans le seul schéma de recette. Ce cas démontre une **perte possible après commit**, pas une garantie de livraison.

Le test Kafka SQLite final ajoute 3/3 événements positifs : total positif final **12 attendus, 12 consommés**. Les 3 événements du diagnostic initial sont comptabilisés séparément. L'échec volontaire constitue 1 tentative supplémentaire attendue en échec et n'est pas masqué dans ce total positif.

## Préservation et nettoyage

Schéma PostgreSQL de recette c05_test_<uuid>, garde-fous de nom et propriété catalog_app ; supprimé à la fin. Six produits de catalog.products et séquence **7/is_called=false** identiques avant/après ; source SQLite initiale SHA-256 inchangée. Les empreintes des 105 fichiers Analytics et l'état Git du dépôt principal concordent avant/après. Relais TCP PostgreSQL temporaire supprimé, tous les contextes/consommateurs/producers créés fermés.

Les topics créés pendant ces essais uniquement ont été supprimés : un pour le diagnostic initial, quatre pour PostgreSQL/Kafka et un pour le test SQLite final. La liste finale est identique à la liste initiale des cinq topics historiques, y compris le topic de recette d'une ancienne étape, conservé. Aucun reset de groupe, volume ou base historique supprimé. Aucun commit/push. Compose Catalog `config --quiet` et `git diff --check` réussis.

## Livrables et reproduction

Modifiés pendant C05 uniquement :
- services/catalog-service/src/main/resources/application.properties
- services/catalog-service/docker/postgresql/compose.yaml
- services/catalog-service/docker/postgresql/postgresql.env.example

Créés : services/catalog-service/src/test/java/com/msoa/catalog/event/PostgresKafkaIntegrationTest.java ; LAB8_CATALOG/C05/validate_c05.py ; présent RAPPORT_C05.md ; PREUVES_C05.json, baseline.log et maven-c05.log. Le JSON contient les 9 enveloppes vérifiées et les comparaisons ; les logs ne contiennent aucun JWT ou secret réel. Les rapports XML des autres campagnes restent dans target, mais seuls les cinq ensembles réellement exécutés sont retenus pour ce bilan.

Depuis la racine du worktree :

```powershell
python .\LAB8_CATALOG\C05\validate_c05.py `
  --project "C:\Users\ayoub\.codex\worktrees\lab8-catalog-postgresql\API-Gateway-and-Service-Discovery\services\catalog-service" `
  --output "$env:TEMP\catalog-c05-proofs" `
  --java-home "C:\Program Files\Eclipse Adoptium\jdk-17.0.17.10-hotspot"
```

Préconditions : PostgreSQL C02 avec son secret applicatif externe, broker existant au listener localhost:19100, Docker/Python/JDK17/Maven Wrapper disponibles. La recette n'installe rien et ne relance pas C02/C03. La clé JWT de recette est aléatoire, éphémère et distincte de la clé d'équipe. Pour un déploiement Docker, les variables du modèle C04/C05 sont transmises au profil PostgreSQL ; le broker interne reste kafka:9092 sur le réseau existant.

## Limites et point de reprise

La correction augmente la tolérance à une initialisation transitoire et la recette valide trois démarrages ; **la cause historique reste une hypothèse, pas une panne reproduite**. Sans Outbox, crash du processus, saturation de la file ou indisponibilité au-delà des délais peuvent toujours perdre un événement après commit. L'idempotence Kafka n'assure ni atomicité PostgreSQL/Kafka, ni exactly-once inter-systèmes, ni ordre global entre callbacks de transactions concurrentes. Le topic de recette est à une partition/RF1 : aucune validation haute disponibilité ou multi-broker revendiquée.

Contrats, clés, snapshots, eventId et version inchangés ; listener AFTER_COMMIT inchangé. Aucune incompatibilité constatée pour Catalog avec les paramètres Kafka/PG observés du Compose LAB8. Ce résultat n'est pas une validation collective des autres domaines, de CQRS ou d'Analytics.

**Le JAR C04 et les images Docker historiques n'ont pas été reconstruits** : les tests ont utilisé les ressources/classes recompilées. Ne pas utiliser l'ancien JAR comme artefact corrigé ; packaging et recette complète seront à réaliser en C06 après validation. Aucun changement de code métier, JWT ou endpoint pendant C05. Arrêt demandé après C05.
