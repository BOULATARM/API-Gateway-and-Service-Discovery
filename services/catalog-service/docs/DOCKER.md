# Catalog Service — Docker / LAB6

Image publique validée : hamroudi/catalog-service:1.0.0,
digest `sha256:1a16b9bde8d83b49f7da33904fa38a5adec324ce17d07cde7bec8059df4c04bc`, Linux/amd64. Java17/Spring Boot4.1.2 et Kafka historiques
conservés. Build Maven57 tests,40 contrôles HTTP, Kafka4 événements et persistance
validés le9 décembre2026 ; autre machine de coéquipier NON VÉRIFIÉE.

## Build et exécution

Depuis ce service : docker build --platform linux/amd64 -t hamroudi/catalog-service:1.0.0 .
Multi-stage Maven/JDK17 puis Temurin/JRE17, digests vérifiés ; aucun secret au build.
Runtime user10001, WORKDIR/app, EXPOSE8082, exec java -jar, santé GET/products.
Les tests Maven sont exécutés séparément sur ressources isolées ; -DskipTests
pendant le packaging Docker ne constitue pas leur exécution.

Le [Compose collectif](../../../compose.yaml) est unique, à la racine. Il référence
l'image publiée, un volume catalog_data:/app/data, Kafka interne kafka:9092,
catalog-events et un client d'enregistrement périodique30s. Aucun port Catalog
publié dans le Compose final ; le Gateway existant publie18090. L'overlay
../docker/compose.test.yaml est réservé aux tests à projet unique (18082/18190/19100).

## Configuration à l'exécution

- MSOA_JWT_SECRET : Base64 standard d'au moins32 octets aléatoires, obligatoire ;
  jamais une valeur réelle dans Dockerfile, Git, Docker Hub, logs ou captures.
- CATALOG_BIND_ADDRESS0.0.0.0, CATALOG_PORT8082 ; hors Docker, defaults compatibles.
- CATALOG_DATABASE_URL défaut local jdbc:sqlite:./data/catalog.db ; dans l'image,
  jdbc:sqlite:/app/data/catalog.db. SPRING_DATASOURCE_URL peut aussi surcharger.
- CATALOG_INIT_DEMO=true ajoute les7 démos uniquement à une DB neuve ; false
  initialise le schéma seul. DB existante jamais réinitialisée/écrasée/migrée.
- KAFKA_BOOTSTRAP_SERVERS et CATALOG_EVENTS_TOPIC externalisés, défauts historiques
  localhost:9092/catalog-events ; Compose fournit kafka:9092. Pas de brokerlocalhost
  annoncé aux clients Docker internes. Aucun changement JWT/CORS/CRUD ou contratV1.

L'entrypoint SQLite prépare un temporaire transactionnel, contrôle l'intégrité,
crée un lien atomique sans overwrite, puis execJava. Volume neuf accessible UID10001.
Aucune DB binaire dans l'image : schéma historique et seed SQL public approuvé.
Conserver les volumes pour la persistance ; ne pas lancer down -v sur le collectif.
Une instance par volume Catalog est l'usage prévu, pas un stockage partagé HA.

## Démarrage Compose

Provisionner les variables du .env.example racine dans un fichier privé ignoré,
puis docker compose config --quiet et docker compose up -d --pull missing.
Cette commande collective n'est pas une preuve que tous les partenaires fonctionnent.
Seul le périmètre Catalog/Kafka et un Gateway privé ont été exécutés ici.

## Blocage Gateway actuel

Gateway image mouadboulatar/dsbd-gateway:v2 reçoit bien Catalog en HTTP interne200,
mais le registre refuse le hostname catalog-service400 ; /catalog/products503,
y compris après redémarrage. [Proposition minimale](DOCKER_GATEWAY_PROPOSAL.patch)
non appliquée : accord du responsable et nouvelle image nécessaires. Pas de faux
alias loopback/auth-service et aucune suppression des validations du registre.
Le script register-catalog.sh réessaie30s sans prétendre transformer le refus en succès.

## Validation

POST/PUT/DELETE testés seulement sur DB privée, avec JWT HS256 ADMIN signé par une
clé éphémère autorisée ;401/403 et erreurs400/404 contrôlés, aucune autorité ADMIN
fabriquée par Auth. Kafka Created/Updated/Deleted après commit, snapshots et clés
validés, aucun événement réussi sur opérations refusées. ID8 persistant après
recréation et après pull ; le schéma INTEGER PRIMARY KEY peut réutiliser un ID.
Publication best effort sans Outbox inchangée. CORS localhost5173/5174 inchangé.

Ne pas confondre pull local/caches et validation chez un coéquipier, ni les tests
Catalog avec Auth réel/Inventory/Orders/Payments/Shipping. Code partenaire et
Analytics B1–B5 absents de cette contribution. Nouveau runtime futur : nouvelle
version d'image et nouvelle validation, pas remplacement silencieux de1.0.0.
