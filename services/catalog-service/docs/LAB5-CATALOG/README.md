# LAB 5 — Intégration individuelle Catalog

Validation exécutée le **3 décembre 2026**, branche
`codex/lab5-catalog-integration`, base collective
`5e05b6de977a33dda3f7fd2a33149b62d47fbb0a`.
Le fetch n'a montré aucune divergence main/origin/main. La contribution Orders
reste sur sa branche distante ; aucune fusion, aucun commit ni push.

## Périmètre et architecture

```text
Client HTTP → Gateway FastAPI existant → registre/discovery en mémoire
                         ↓ catalog-service → /products...
                Catalog Spring Boot → JDBC/SQLite temporaire ou locale
                         ↓ AFTER_COMMIT → exécuteur borné → Kafka
```

Un seul Gateway, celui du collègue ; aucun fichier `api-gateway/`, Auth ou Shipping
n'a été modifié. Aucun frontend, Analytics, historique Git individuel, base active,
JAR ou target n'est importé comme contenu à publier. Le schéma de référence
`data/schema.sql` est exporté en lecture seule depuis la démo ; il n'est pas
exécuté automatiquement. `data/demo/catalog-demo.db` contient sept produits,
son intégrité est `ok`. Java, configuration, tests et démo importés sont inchangés.

## Contrat de routage

| Accès | Adresse par défaut | Traduction |
|---|---|---|
| Catalog direct | http://127.0.0.1:8082 | /products et /products/{id} |
| Gateway prévu | http://127.0.0.1:8080 | /catalog/products → /products |
| Gateway réellement testé | http://127.0.0.1:8088 | même contrat, port adapté |
| Registre | POST /registry/register | name=catalog-service, address=URL locale |
| Consultation | GET /registry/services | services.catalog-service |

Le port **8080 était occupé par java.exe PID 8272**, réponse Jetty 12.1.5 HTTP403
avec redirection de connexion ; ce n'était pas le Gateway FastAPI. Ce processus
n'a pas été arrêté. Le Gateway existant a été lancé sur **8088**, seul changement
d'argument de lancement. La validation sur 8080 reste non réalisée. Les ports
8082 et 9192 étaient libres ; aucun Shipping n'a été interrompu.

Le proxy retire le préfixe `/catalog`, transmet query string, Authorization,
méthode et corps. Les règles JWT et CORS restent dans Catalog. Aucune inscription
automatique ajoutée : le registre est volatile, à remplir après un redémarrage.

## Résultats réels

| Vérification | Résultat |
|---|---|
| Maven clean package, Java17 | BUILD SUCCESS |
| Suite complète existante | 57 tests, 0 échec, 0 erreur, 0 ignoré |
| Environnement Python isolé | exigences exactes installées, pip check OK |
| Lecture directe / via proxy | 7 produits identiques ; ID consulté identique |
| Recherche | nom et description : mêmes produits attendus et retournés |
| Filtres | catégorie, minimum, maximum, bornes combinées : OK |
| Tris | name et price, asc et desc : ordre attendu vérifié |
| Combinaison, aucun résultat, LIKE littéral | OK |
| Paramètres invalides | 400 direct et proxy |
| ID inexistant | 404 direct et proxy |
| JWT de test ADMIN sur GET | 200 direct et proxy |
| Bearer invalide | 401 direct et proxy |
| POST sans JWT / JWT USER | 401 / 403, aucune écriture |
| CORS localhost5173 et 5174 | Access-Control-Allow-Origin transmis correctement |
| Service absent du registre | 503 |
| Après arrêt Catalog8082, ancienne adresse | 503 |
| Réinscription Catalog9192 | 200, même liste de sept produits |
| Gateway pendant relocalisation | PID 28260 constant, aucun redémarrage |
| Base temporaire de la démonstration HTTP | SHA256 inchangé |
| Processus HTTP de test | tous arrêtés à la fin |

34 observations HTTP sont enregistrées dans
`evidence/http-integration.json`, avec statuts et réponses réelles. Les réponses
JSON d'erreur sont comparées hors timestamp, généré à chaque appel ; le chemin
backend et les autres champs sont comparés. Les tests ne sont pas des captures
de navigateur et ne prouvent pas l'intégration frontend ou Auth réelle.

### Non-régression Kafka et réserve sur l'historique

Le test réel `ProductEventIntegrationTest` a créé son topic UUID isolé, puis
vérifié ProductCreated/ProductUpdated/ProductDeleted, clé aggregateId, snapshots,
JSON, absence d'événement après rollback et accusés de publication.
Voir `evidence/kafka-observations.json` pour le nom exact du topic. Rétention
du topic de test : une heure ; il n'a pas été supprimé. Les 56 autres tests
comprennent contrats, transactions, erreurs Kafka simulées et sécurité JWT.

Le conteneur existant `msoa-kafka`, précédemment arrêté depuis huit jours,
a été démarré avec `docker start msoa-kafka` ; ni recréation ni changement de
compose. `catalog-events` a gardé son **offset de fin 8 avant/après les tests**.
En fin d'intervention, son offset de début est **8**, donc l'intervalle retenu
est vide. Les messages historiques ne sont plus consultables actuellement.
La rétention historique documentée de sept jours est une explication compatible,
mais le moment et la cause exacte ne sont pas établis : aucun offset de début
n'a été relevé avant le redémarrage. Aucune commande de suppression, rétention,
reset de groupe ou publication sur ce topic n'a été exécutée. Aucun événement
historique n'a été recréé artificiellement. Kafka reste actif à la fin.

## Limites et coordination équipe

- Réserve d'environnement : 8080 indisponible ; validation réelle sur 8088.
- Auth réelle non intégrée : le token actuel d'Auth ne contient pas `role` et
  utilise des octets de signature à coordonner avec le Base64 décodé de Catalog.
  Aucune règle n'a été affaiblie ; les JWT éphémères sont exclusivement de test.
- Le bonus global Analytics et la validation de deux vrais services ne font pas
  partie de ce périmètre individuel ; ils restent à réaliser collectivement.
- Enregistrement manuel et volatil ; pas de heartbeat ni de haute disponibilité.
- Les limites de transparence du proxy relevées en phase1 ne sont pas corrigées.
  Elles n'ont pas bloqué les scénarios Catalog exécutés ici. Aucun comportement
  non testé (cookies multiples, chemins encodés, navigateur) n'est validé ici.
- Publication après commit best effort sans Outbox : panne/saturation/arrêt
  peuvent perdre un événement malgré la réussite REST ; voir ../EVENTS.md.
- Prévoir une politique d'archivage/rétention pour les futures preuves Kafka ;
  ne pas modifier la rétention collective sans accord de son responsable.

## État et suite

Verdict : **intégration individuelle validée avec réserves d'environnement**.
Le scénario demandé fonctionne avec le Gateway intact, sur 8088. Cela ne vaut
pas validation de l'ensemble du LAB5 ni de l'intégration Auth/Inventory/Orders.

Voir [COMMANDS.md](COMMANDS.md), [CAPTURES.md](CAPTURES.md) et les preuves.
Le futur commit doit être limité à `services/catalog-service/` après revue.
Les fichiers sont laissés non suivis, sans staging, commit ou push automatique.

Les 47 fichiers collectifs initiaux, dont les cinq fichiers Gateway, sont identiques par SHA-256. Les 42 fichiers du Catalog original surveillés sont inchangés. Les preuves .txt conservent les sorties réelles ; seuls les espaces de fin de ligne du journal Maven ont été normalisés pour Git. Le journal brut .log reste local et ignoré. La liste exacte des nouveaux fichiers figure dans evidence/files-to-publish.txt ; les empreintes sont dans evidence/integrity.json. Aucun secret ou JWT littéral détecté par les contrôles ciblés du nouveau périmètre. git diff --check ne couvre pas les fichiers non suivis : ils ont aussi été contrôlés individuellement sans index.


## Préparation de publication — confidentialité

Avant le premier commit, les chemins personnels dans les copies de preuves
ont été remplacés par `<collective-repository>`, `<temporary-directory>`,
`<user-home>` et `<JDK-17>`. Les sorties de tests et leurs résultats restent
inchangés ; les journaux bruts demeurent locaux et ignorés. Les états Git et
mentions « non suivi / aucun commit » plus haut décrivent la fin de phase 2.
Cette préparation ne rejoue aucun test et ne modifie aucun code applicatif.
La base démo a été relue : sept produits fictifs, images de démonstration,
aucune table de comptes ou de données personnelles, intégrité SQLite `ok`.
