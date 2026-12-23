# LAB8 — Finalisation Catalog : C06, C07 et préparation C08

23 décembre 2026 — **Contribution individuelle Catalog validée ; intégration collective avec réserves externes.** C06 VALIDÉ, C07 Catalog VALIDÉ en projet isolé / Gateway-Auth NON VALIDÉS, préparation C08 effectuée. Aucun commit, push, PR ou fusion exécuté.

## C06 : recette et artefacts

Worktree `C:\Users\ayoub\.codex\worktrees\lab8-catalog-postgresql\API-Gateway-and-Service-Discovery`, branche `ayoub/lab8-catalog-postgresql`, HEAD et origin/main `afbfa920168287a6e3180781a63d5619c4d9813d`. Fetch réussi, aucun nouveau commit sur main (0/0), aucune fusion nécessaire. Les modifications C04/C05 sont conservées. Aucun audit ou exercice C00–C05 refait : leurs scripts sont réutilisés pour cette unique campagne finale autorisée.

**Maven clean package : BUILD SUCCESS, 66 tests réussis, 0 échec, 0 erreur, 0 ignoré.** Java 17, Spring Boot 4.1.2. Détail : sécurité 39 ; contrats événementiels 3 ; publisher 6 ; métier/événements SQLite 7 ; contexte Boot 1 ; PostgreSQL HTTP/JDBC réel 7 ; Kafka réel + SQLite 1 ; PostgreSQL/Kafka réel 2. Les quatre contextes PG/Kafka de ce dernier ensemble couvrent trois démarrages puis une indisponibilité contrôlée ; aucun mock du moteur PostgreSQL ou du broker pour ces intégrations.

CRUD, IDs, prix de longue précision, recherche casse/accents et métacaractères, filtres/tris, validations HTTP, JWT 401/403/ADMIN, contraintes SQL, transactions/rollback et écritures concurrentes passent. PostgreSQL et Kafka réels utilisent des schémas/topics uniques. Les tests Kotlin/partenaires ne sont pas revendiqués. La compatibilité SQLite demeure couverte par les tests historiques actifs.

La campagne finale recompte 9 événements PostgreSQL/Kafka et 3 SQLite/Kafka positifs, sans perte/doublon observé ; les traces détaillées sont dans PREUVES_FINALES.json/maven-final.log. L'essai d'indisponibilité conserve HTTP 201/commit et comptabilise l'échec attendu. Il ne s'agit pas d'une garantie de livraison. Les 6 lignes migrées C02/C03 et la séquence 7/non consommée sont identiques avant/après les tests. Les 105 fichiers Analytics du dépôt principal ont les mêmes empreintes.

JAR actualisé : `services/catalog-service/target/catalog-service-0.0.1-SNAPSHOT.jar`, 64204574 octets, SHA-256 `6d94157f270c487f853466c4d6fb00644aa373699f96dde609cb2b4433c0042c`. Inspection : JAR Boot exécutable, profil postgresql et valeurs C05 10000/5000/20000 présents ; librairies kafka-clients-4.2.2.jar, postgresql-42.7.14.jar, spring-kafka-4.1.2.jar. Artefact généré ignoré par Git.

Image **catalog-service:lab8-postgresql**, ID `sha256:e79408137a2819b4c9ffd733d603f4353c473f1504d241b726671af976440e1f`, construite réellement depuis le Dockerfile existant avec Java17. Le build d'image saute les tests, déjà exécutés intégralement hors build ; aucune confusion entre ces deux résultats. Le tag LAB6 hamroudi/catalog-service:1.0.0 n'a pas été écrasé ni republié. Aucune image poussée.

## C07 : Compose et initialisation reproductible

Seuls trois services Catalog sont ajoutés à compose.lab8.yaml :

- catalog-postgres : image officielle PostgreSQL17.12 épinglée au digest C02, base catalog_db, admin d'initialisation et utilisateur catalog_app non-superutilisateur, secrets via fichiers externes, réseau privé internal, volume catalog_postgres_data, healthcheck pg_isready. Aucun port hôte PostgreSQL. Mémoire plafonnée à 256MiB.
- catalog-service : image locale ci-dessus, profil postgresql, URL catalog-postgres:5432/catalog_db?currentSchema=catalog, mot de passe fichier secret, clé HS256 externe, Kafka collectif kafka:9092/catalog-events, délais C05 externalisés ; healthcheck HTTP hérité de l'image ; dépendances PG healthy et kafka-init terminé ; mémoire 512MiB, port localhost configurable (18092 par défaut).
- catalog-registration : script Catalog existant, enregistrement périodique dans /registry/register après santé Catalog et démarrage Gateway ; aucune modification du Gateway/Registry.

Les services Auth/Shipping et tous les autres blocs partenaires sont **identiques après normalisation docker compose config** à ceux d'avant modification. Aucun nouveau broker Kafka/RabbitMQ ajouté. Compose config réussit, ainsi que sa variante isolée.

`10-init-catalog.sh` reprend C02 et crée le rôle minimal/schéma privé. `20-catalog.sql` reprend le schéma C03 et les **six produits initiaux** de l'archive pédagogique identifiée, sans l'ancienne démonstration SQLite à sept produits. IDs1–6, NUMERIC, contraintes/defaults, propriétaire applicatif et prochain ID7 sont contrôlés. Aucun événement n'est émis par ce chargement SQL.

Ces scripts sont montés dans docker-entrypoint-initdb.d : l'image officielle les exécute **uniquement si PGDATA est vide**. Pas d'UPSERT ou remise à zéro au démarrage applicatif, spring.sql.init.mode=never. Ne jamais lancer ces SQL manuellement sur une base existante. Pour le volume C02 existant, conserver ses données et son secret : utiliser la configuration C04 dédiée ; ne pas brancher arbitrairement un autre volume au nouveau service. Une initialisation interrompue impose un diagnostic manuel, pas un reset automatique.

### Résultats Docker réellement observés

Projet isolé **catalog-lab8-final-55b07d70**, application **http://127.0.0.1:52632**. Catalog et PG **healthy**, version PG17.12, catalog_app non-superuser/non-createdb/non-createrole. Six produits initialisés identiques aux six produits C03, tous attributs comparés, ID suivant initial7. Aucun fichier privé C02/C03 nécessaire à ce premier démarrage : scripts et six lignes se trouvent dans le dépôt ; seuls les secrets locaux doivent être fournis.

CRUD HTTP de recette : produit7 créé/modifié/supprimé ; **3 événements attendus/consommés**, clés7, UUID distincts et snapshots comparés ; POST sans JWT401 et JWT USER403. Seuls les six produits demeurent ensuite. L'identité du nouveau volume a normalement avancé à 8 après ce CRUD ; celle du volume historique C02 reste7.

Persistance : témoin technique707 conservé après redémarrage du **nouveau** PostgreSQL ; application recréée sur le même volume, six produits intacts ; seule la table témoin est supprimée. Volume `catalog-lab8-final-55b07d70_catalog_postgres_data` conservé. Aucun volume, processus ou cluster historique arrêté/supprimé. Les deux nouveaux conteneurs restent actifs pour revue ; aucun arrêt global proposé.

Le broker existant LAB6 compatible LAB8 est réutilisé. Une connexion réseau manuelle avec alias unique a évité un alias catalog-service concurrent sur le réseau historique. Seul un topic de recette dédié a été créé puis supprimé. La procédure normale collective utilise le réseau par défaut et le kafka-init existants, sans ce raccord de validation.

Le collecteur de preuves a rencontré une erreur finale : il supposait que le premier montage était le volume, alors que c'était un secret. Les tests avaient terminé ; sélection explicite de PGDATA corrigée et métadonnées relues, sans rejouer les expériences. Aucun résultat de test masqué.

### Gateway et Auth : limites externes

Gateway existant http://127.0.0.1:18190 : GET /registry/services=200, registre vide ; GET /catalog/products=**503**, Service unavailable: catalog-service. La recette n'a pas détourné son registre vers la nouvelle instance ni modifié son code. La registration Catalog est configurée pour un déploiement collectif, mais **le parcours via Gateway reste non validé**. Démarrage coordonné du Gateway/registration nécessaire.

**Auth réel non testé : aucun service Auth actif.** Ni code ni base partenaire modifiés. Analyse du contrat présent : Auth signe HS256 avec les octets UTF-8 de DJANGO_SECRET_KEY ; Catalog décode MSOA_JWT_SECRET depuis Base64. L'équipe doit fournir **MSOA_JWT_SECRET=Base64(UTF8(AUTH_SECRET_KEY))**, avec au moins32 octets après décodage, et un compte réellement ADMIN. Les clés de recette sont éphémères et ne prouvent pas cette configuration collective. CUSTOMER/USER n'accordent pas ADMIN. Ne pas réutiliser les clés de recette en équipe.

## Reprise et démarrage après clonage

Depuis la racine du dépôt :

```powershell
python services/catalog-service/docker/postgresql/prepare_secrets.py --directory runtime-data/catalog-lab8
# Copier .env.example vers .env (ignoré), définir les secrets partenaires et la clé JWT coordonnée.
# Les deux fichiers mot de passe créés ne sont jamais affichés ni écrasés par le script.
docker compose --env-file .env -f compose.lab8.yaml config --quiet
docker compose --env-file .env -f compose.lab8.yaml build catalog-service
# Si Kafka collectif et kafka-init existent déjà / sinon coordonner leur démarrage avec l'équipe :
docker compose --env-file .env -f compose.lab8.yaml up -d catalog-postgres catalog-service
# Gateway doit être opérationnel ; ce service peut entraîner ses dépendances partenaires :
docker compose --env-file .env -f compose.lab8.yaml up -d catalog-registration
curl.exe http://127.0.0.1:18092/products
```

Ne pas exécuter ces commandes contre un projet historique sans vérifier nom/ports/volumes ; ce sont les commandes du déploiement collectif proposé, non un déploiement global réalisé pendant cette mission. Pour reproduire la recette locale isolée, utiliser validate_compose.py après construction de l'image ; il crée un nouveau projet/volume, utilise le broker existant et laisse les deux conteneurs actifs. validate_final.py réutilise les procédures C04/C05 et exécute clean package avec les deux schémas isolés puis supprime seulement ses ressources temporaires. Ces scripts de recette sont adaptés aux infrastructures locales nommées dans leurs sources ; le Compose applicatif ne dépend pas de ces noms historiques.

## Matrice de conformité et préparation C08

| Questions | Contribution | État individuel / collectif |
|---|---|---|
| Q1–Q5 | Choix PostgreSQL / argumentation C01 déjà validée | Acquis, non rejoué |
| Q6 | PostgreSQL17 persistant C02 ; nouveau déploiement Compose vérifié | Individuel validé |
| Q7 | Source initiale six produits, migration C03 ; initialisation clonable conforme | Individuel validé |
| Q8 | JDBC/DAO, profil, REST, JWT et compatibilité SQLite | Individuel validé, recette finale66/66 |
| Q9–Q12 | Responsabilités collectives hors Catalog à coordonner | Non revendiquées ici ; pas de reprise Analytics/CQRS |
| Q13 | Producer Catalog après commit, contrats et recette Kafka réelle | Individuel validé ; intégration de tous les domaines non certifiée |
| Q14 | Responsabilité collective à coordonner | Hors périmètre individuel ; pas de validation inventée |

Publication best effort sans Outbox : crash, file saturée ou délais dépassés peuvent perdre un événement après commit. Aucune garantie exactly-once PG/Kafka. La cause historique de l'erreur initiale n'a pas été naturellement reproduite ; la correction des délais et ses recettes passent. Aucun test HA multi-broker revendiqué.

Git : branche locale inchangée, origin/main à jour, index vide, diff --check réussi. Diff limité à Catalog, deux configurations racine nécessaires et LAB8_CATALOG. **105 fichiers Analytics préservés dans le dépôt principal**, aucun fichier Analytics candidat. .env réels, runtime-data, secrets, sauvegardes privées, target/JAR et preuves/logs sont ignorés ; seuls modèles non secrets, SQL/init, tests, scripts et rapports utiles sont candidats. Aucune occurrence des secrets réels utilisés n'a été trouvée dans les fichiers candidats. Les rapports historiques C04/C05 restent conservés ; aucun nouveau rapport séparé C06/C07/C08.

Fichiers suivis modifiés : .env.example, compose.lab8.yaml, services/catalog-service/docker/entrypoint.sh, services/catalog-service/pom.xml, services/catalog-service/src/main/java/com/msoa/catalog/repository/ProductRepository.java, services/catalog-service/src/main/java/com/msoa/catalog/service/ProductService.java, services/catalog-service/src/main/resources/application.properties.

Nouveaux fichiers candidats : LAB8_CATALOG/.gitignore, LAB8_CATALOG/C04/RAPPORT_C04.md, LAB8_CATALOG/C04/validate_c04.py, LAB8_CATALOG/C05/RAPPORT_C05.md, LAB8_CATALOG/C05/validate_c05.py, LAB8_CATALOG/FINALISATION/compose.validation.yaml, LAB8_CATALOG/FINALISATION/validate_compose.py, LAB8_CATALOG/FINALISATION/validate_final.py, services/catalog-service/docker/postgresql/10-init-catalog.sh, services/catalog-service/docker/postgresql/20-catalog.sql, services/catalog-service/docker/postgresql/compose.yaml, services/catalog-service/docker/postgresql/postgresql.env.example, services/catalog-service/docker/postgresql/prepare_secrets.py, services/catalog-service/src/main/resources/application-postgresql.properties, services/catalog-service/src/test/java/com/msoa/catalog/PostgresCatalogIntegrationTest.java, services/catalog-service/src/test/java/com/msoa/catalog/event/PostgresKafkaIntegrationTest.java ; plus le présent rapport. Inventaire précis et contrôles dans PREUVES_AUDIT_GIT.json (local ignoré). L'index n'est pas rempli automatiquement.

**Message de commit proposé :**
`feat(catalog): integrate PostgreSQL persistence and reliable Kafka startup for LAB8`

**PR proposée, en brouillon, vers main :**
Titre : `LAB 8: Integrate Catalog PostgreSQL persistence and Kafka publication`
Description : Catalog ajoute un profil PostgreSQL privé, conserve SQLite et les contrats REST/JWT/Kafka, adapte le tri/verrouillage JDBC et élargit les délais Kafka à froid. Compose LAB8 ajoute uniquement les ressources Catalog et une initialisation non destructive des six produits pédagogiques. Validation : 66 tests réussis sans ignoré, image locale construite, CRUD/PG/persistance et 3 événements Docker vérifiés. Réserves : Gateway503/registre vide, Auth collectif non démarré, publication best effort sans Outbox et cause historique non reproduite. Aucun changement Analytics/CQRS/partenaire.

Preuves essentielles à présenter au futur compte rendu : fin de maven-final.log (66/0/0), santé des deux conteneurs, GET de six produits, comparaison SQL/identité initiale, trois enveloppes dans PREUVES_COMPOSE.json, volume persistant et Gateway503/registre vide. Ne jamais afficher .env, docker inspect complet, JWT ou mots de passe dans une capture.

**Arrêt avant publication : aucun commit/push/fusion ni PR créée. Autorisation explicite attendue pour C08/publication.**
