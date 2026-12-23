# LAB8 — C04 : Adaptation Catalog Service à PostgreSQL — Q8

23 décembre 2026 — **Verdict C04 : VALIDÉ.** C05 non commencée.

## Isolation et périmètre

Branche `ayoub/lab8-catalog-postgresql`, worktree `C:\Users\ayoub\.codex\worktrees\lab8-catalog-postgresql\API-Gateway-and-Service-Discovery`, base `afbfa920168287a6e3180781a63d5619c4d9813d` demandée, même si la branche locale main pointe encore vers un ancien commit. Worktree créé puis attaché à la conversation. Dépôt original sur `ayoub/analytics-global-integration`, HEAD et statut inchangés ; les empreintes des **105 fichiers Analytics non suivis** sont identiques. Aucun déplacement, stash, commit ou push.

## Adaptations minimales

1. POM : pilote `org.postgresql:postgresql`, scope runtime, **42.7.14 réellement résolu par le BOM Boot 4.1.2**. SQLite reste disponible ; aucune version PostgreSQL forcée, aucun JPA/Hibernate ajouté. Java 17 réel pour compilation/tests et JAR ; classes major version 61.
2. Profil explicite `postgresql` : pilote PG, URL vers `catalog_db?currentSchema=catalog`, utilisateur `catalog_app`, mot de passe externe. `spring.sql.init.mode=never` demeure actif ; aucun DDL/seed au démarrage. Sans ce profil, le chemin historique SQLite reste celui d'application.properties, inchangé.
3. Repository : `LOWER(name)` remplace `name COLLATE NOCASE`, SQL portable avec tri déterministe secondaire par id ; paramètres et listes blanches de tri conservés. La catégorie reste une égalité exacte, comme historiquement. Recherche LOWER/LIKE et échappement littéral !/%/_ inchangés ; tests ASCII et texte accentué effectués sur PG. Les règles linguistiques Unicode dépendent du moteur/collation : SQLite n'effectue pas le même case-folding Unicode, aucune normalisation universelle n'est prétendue.
4. `INSERT ... RETURNING` conservé : compatible PG et SQLite, aucune clé codée en dur. Les prix restent BigDecimal/JDBC NUMERIC sans conversion en double dans l'application et sans limitation arbitraire d'échelle. Aucune modification des six champs JSON ou des DTO.
5. Avant PUT/DELETE : lecture `FOR UPDATE` dans la transaction existante, activée par le profil PG uniquement. Les écritures concurrentes du même produit attendent la libération de sa ligne ; les snapshots avant/après suivent les changements réellement validés. La lecture GET ne prend pas ce verrou. Pas de verrou PG envoyé à SQLite.
6. Entrypoint : branche JDBC PostgreSQL avant le traitement SQLite, lecture du mot de passe via fichier externe facultatif ; aucune tentative d'initialisation SQLite pour une URL PG. Dockerfile inchangé ; les images LAB6 publiées ne sont ni reconstruites ni remplacées. Compose dédié ne lance que Catalog, en réutilisant les réseaux PG/Kafka existants ; aucun fichier Compose collectif modifié.

## Résultats réels

Commande automatisée : `mvnw.cmd --batch-mode --no-transfer-progress clean package -Dcatalog.postgres.test.url=...` avec Java **17.0.17**, mot de passe C02 chargé hors dépôt et clé JWT de test aléatoire éphémère.

**BUILD SUCCESS** : 64 tests recensés, **63 réussis, zéro échec/erreur, un ignoré** (test Kafka réel opt-in non demandé pour C04).

| Campagne | Réussis | Portée |
|---|---:|---|
| PostgreSQL réel | 7 | HTTP CRUD/201/204/404, défauts, prix fractionnaire longue précision, IDs, recherche casse/accents/métacaractères littéraux, catégorie, prix, tris et critères combinés ; paramètres/DTO invalides 400 ; JWT anonyme 401 et USER 403 pour les trois écritures, ADMIN réel signé avec clé de recette ; contraintes SQL ; rollback ; visibilité après commit ; 8 insertions concurrentes et 4 modifications concurrentes d'une même ligne |
| Sécurité historique | 39 | Convertisseur de rôle, règles d'accès, JWT valides/invalides/expirés et algorithmes refusés ; code sécurité inchangé |
| Contrats et publication événements | 16 | 3 contrats JSON, 6 publications et erreurs, 7 tests métier SQLite/événements/rollback |
| Contexte Boot historique | 1 | Démarrage de contexte avec ressource SQLite temporaire |

Les tests PostgreSQL utilisent un schéma unique `c04_test_<uuid>` dans la base Catalog, créé par l'administrateur C02 puis appartenant à catalog_app. Le compte applicatif reste non-superutilisateur. Le test refuse explicitement un schéma non préfixé c04_test_. Les TRUNCATE/DDL/écritures de recette ne concernent que ce schéma ; il est supprimé après exécution. Un relais TCP éphémère Docker expose uniquement localhost sur un port alloué, pour que Maven Windows atteigne le PG privé ; aucun changement du port/réseau du conteneur PG C02. Relais supprimé après recette.

**JAR réellement démarré** avec profil postgresql sur `http://127.0.0.1:58419` : GET /products renvoie les **6 produits initiaux** et chaque GET /products/1 à /6 concorde. Seules ces lectures ont visé le schéma migré. Processus de recette PID 43324 arrêté ; aucun service historique arrêté. Six produits inchangés, séquence de catalog.products toujours **7 / is_called=false**, SHA-256 de la source SQLite initiale inchangé.

Entrypoint réellement exécuté dans des conteneurs éphémères issus de l'image existante, avec script corrigé monté en lecture seule : branche PG sans SQLite **PASS** ; initialisation SQLite historique dans /tmp privé **PASS**, 7 produits de démonstration. Compose `config --quiet` **SUCCESS** ; image C04 non construite et déploiement Compose non revendiqué. `git diff --check` **SUCCESS**.

Bibliothèques présentes dans le JAR : kafka-clients-4.2.2.jar, postgresql-42.7.14.jar, spring-jdbc-7.0.10.jar, spring-kafka-4.1.2.jar, sqlite-jdbc-3.54.1.0.jar. SHA-256 JAR : `5ab24f9066c4dc4e527e7eff94630a9485247c135b15554017898ede8551e806`.

## Kafka et limites

Code événementiel et config Kafka inchangés, listener AFTER_COMMIT/fallbackExecution=false conservé. Le test PG utilise une transaction JDBC réelle et un éditeur Kafka substitué pour vérifier la visibilité du commit et l'absence de publication après rollback ; il ne simule pas le moteur PostgreSQL. Les contrats et erreurs immédiates/asynchrones sont couverts par les tests historiques. **Aucun message envoyé au broker pendant la recette C04.** La livraison réelle au broker n'est pas revalidée ; le premier événement à froid et l'absence d'Outbox restent des limites connues réservées à C05. Pas de transaction atomique PG/Kafka ajoutée.

Le schéma préexistant C03 doit être disponible : aucun mécanisme de migration automatique ni remise à zéro. Les séquences PG peuvent présenter des trous après rollback, comportement normal et sans collision ; la séquence du jeu migré n'a pas été consommée. La concurrence vérifiée reste limitée au poste (4 threads) : aucun benchmark ou test distribué revendiqué. Les erreurs DB non déclenchées par une entrée API invalide ne reçoivent pas une nouvelle traduction HTTP artificielle ; comportement historique conservé.

Anomalies de recette corrigées : premier relais sur réseau internal sans port hôte utilisable ; puis clé de test 48 octets insuffisante pour fabriquer le contrôle HS512, remplacée par 64 octets ; fermeture explicite du handle SQLite temporaire Python. Aucune modification du décodeur JWT pour résoudre ces problèmes. Premier log Maven conservé, erreurs non masquées. Aucun échec restant dans la campagne finale.

## Reproduction

### Vérifications automatisées

Docker C02 actif, image Python existante pour le relais, Python et JDK17 locaux, accès Maven existant. Le script réutilise les secrets C02 montés dans le conteneur, sans les afficher. Il ne relance ni C02 ni C03 et ne remigre aucune donnée.

```powershell
python .\LAB8_CATALOG\C04\validate_c04.py `
  --project .\services\catalog-service `
  --output "$env:TEMP\catalog-c04-proofs" `
  --java-home "C:\Program Files\Eclipse Adoptium\jdk-17.0.17.10-hotspot"
```

Utiliser des chemins absolus pour --project et --output si nécessaire. Le mot de passe applicatif est lu par défaut dans le répertoire privé C02 ; --password-file permet un chemin différent. Le script requiert des privilèges Docker locaux et conserve le schéma Catalog migré intact.

### Démarrage Docker reproductible

Depuis services/catalog-service, copier docker/postgresql/postgresql.env.example **hors du dépôt**, corriger le chemin du fichier secret C02 et le réseau Kafka existant, injecter la vraie clé partagée MSOA_JWT_SECRET uniquement dans l'environnement local. Ne pas mettre la clé dans le modèle versionné. Le port exemple 18082 doit être libre, sinon changer CATALOG_HTTP_PORT. Dockerfile existant construit un nouveau tag local distinct de l'image historique.

```powershell
docker compose --env-file C:\chemin-prive\catalog-postgresql.env -f docker/postgresql/compose.yaml config --quiet
docker compose --env-file C:\chemin-prive\catalog-postgresql.env -f docker/postgresql/compose.yaml up -d --build catalog
curl.exe http://localhost:18082/products
```

Ces commandes de déploiement sont proposées, **non exécutées dans C04** ; ne pas lancer simultanément une autre instance sur le même port. Compose ne crée ni PG, ni volume, ni topic ; PG C02/C03 et Kafka doivent déjà exister. Pas de nouvelle image publiée ni de communication partenaire validée par ces seules commandes.

Pour un JAR natif Windows, PostgreSQL C02 n'a pas de port hôte : la recette fournit son propre relais temporaire. Ne pas utiliser directement localhost:5432 sans exposition autorisée. Pour Docker, l'URL reproductible est jdbc:postgresql://lab8-catalog-postgres:5432/catalog_db?currentSchema=catalog avec SPRING_PROFILES_ACTIVE=postgresql.

## Fichiers et preuves

Modifiés : services/catalog-service/pom.xml ; docker/entrypoint.sh ; src/main/java/com/msoa/catalog/repository/ProductRepository.java ; src/main/java/com/msoa/catalog/service/ProductService.java.

Créés : application-postgresql.properties ; PostgresCatalogIntegrationTest.java ; docker/postgresql/compose.yaml ; docker/postgresql/postgresql.env.example ; LAB8_CATALOG/C04/validate_c04.py ; présent RAPPORT_C04.md.

Preuves locales non ajoutées à Git : `C:\Users\ayoub\Desktop\m2_S3\microservices\TP\LAB8_CATALOG\C04` — PREUVES_C04.json, maven-c04.log, maven-c04-initial.log et startup-c04.log. Elles contiennent les résultats réels, inventaire des tests, comparaisons des six produits/séquence, empreintes Analytics et contrôles d'entrypoint. Aucun secret/JWT conservé.

**Q8 traitée. Arrêt après C04 ; attendre validation explicite avant C05.**
