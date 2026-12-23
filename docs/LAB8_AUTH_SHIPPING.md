# LAB8 - Data Management in Microservices

## Informations

- Etudiant : Mouad Boulatar
- Formation : Master DSBD
- Perimetre individuel : Auth Service et Shipping Service
- Technologies : Django, PostgreSQL, Kafka, Kubernetes, NGINX

## Q1 - Replication strategy

L'architecture retient une strategie Single Leader pour
les futures replicas de bases de donnees.

PostgreSQL constitue actuellement la source unique des
lectures et des ecritures.

Les trois replicas applicatifs de chaque microservice
partagent la meme base logique.

La replication applicative est implementee.
La replication PostgreSQL multi-instance ne l'est pas.

## Q2 - Synchronous and asynchronous replication

Les transactions locales PostgreSQL sont synchrones
du point de vue de l'application.

Une replication PostgreSQL synchrone serait adaptee
aux donnees critiques, avec un cout de latence.

Une replication asynchrone serait adaptee aux lectures
secondaires et aux traitements analytiques.

La propagation des evenements Kafka vers les futurs
read models est asynchrone.

Aucune replication PostgreSQL inter-instance n'est
actuellement configuree.

## Q3 - Consistency requirements

### Auth Service

La creation d'un utilisateur et l'unicite de son email
necessitent une coherence forte dans la base locale.

La verification des identifiants utilise la base
PostgreSQL du service.

Les statistiques analytiques peuvent utiliser une
coherence eventuelle.

### Shipping Service

La creation d'une expedition, l'unicite de order_id
et les transitions de statut necessitent une coherence
transactionnelle locale.

Les tableaux de bord peuvent utiliser une coherence
eventuelle via Kafka.

## Q4 - CAP theorem

En cas de partition reseau entre un microservice et
PostgreSQL, les operations necessitant la base ne
doivent pas confirmer une ecriture non validee.

La coherence est privilegiee au detriment de la
disponibilite de ces operations.

Les projections analytiques peuvent rester consultables
avec des donnees temporairement anciennes.

L'installation actuelle est mono-instance et ne
constitue pas un cluster PostgreSQL CP distribue.

## Q5 - Database selection

PostgreSQL 17 est retenu pour Auth et Shipping.

Justifications :

- Transactions ACID.
- Contraintes d'unicite.
- Verrouillage des lignes.
- Gestion des acces concurrents.
- Integration Django ORM.
- Persistance Kubernetes.

SQLite reste disponible pour le developpement et
les tests locaux.

PostgreSQL introduit un cout supplementaire de
configuration, administration et maintenance.

## Q6 - Database containerization

Image : postgres:17

Configuration Kubernetes :

- Deployment : postgres-deployment
- Service : postgres-service
- Port : 5432
- PVC : postgres-pvc
- Capacite : 2Gi
- Bases : auth_db et shipping_db

Les identifiants sont fournis via Kubernetes Secrets.

Les deux bases logiques sont hebergees sur une meme
instance PostgreSQL.

## Q7 - SQLite data migration

Les migrations Django ont ete executees pour les
deux microservices.

Les sauvegardes SQLite Auth examinees ne contenaient
aucun utilisateur dans les tables users et auth_user.

Une fixture Shipping a permis de restaurer
l'expedition LAB6-TEST-001 dans PostgreSQL.

La restauration a ete verifiee par SQL et API REST.

La comparaison exhaustive de toutes les tables
historiques SQLite n'a pas ete realisee.

## Q8 - Database access adaptation

La configuration Django utilise PostgreSQL lorsque
POSTGRES_HOST est defini.

Variables utilisees :

- POSTGRES_HOST
- POSTGRES_PORT
- POSTGRES_DB
- POSTGRES_USER
- POSTGRES_PASSWORD

Les endpoints REST existants sont conserves.

Trois replicas Auth et trois replicas Shipping
utilisent leurs bases PostgreSQL respectives.

## Q9 - Local transactions and compensation

Scenario propose pour le processus de commande :

1. Creation de la commande.
2. Reservation du stock.
3. Validation du paiement.
4. Creation de l'expedition.
5. Confirmation de la commande.

En cas d'echec, les compensations applicables peuvent
inclure la liberation du stock, le remboursement
et l'annulation de l'expedition.

Shipping implemente la compensation locale :

PREPARING -> CANCELLED

Une expedition deja annulee accepte une nouvelle
demande CANCELLED sans modifier updatedAt.

Les autres transitions interdites retournent HTTP 409.

## Q10 - Saga coordination

Une orchestration centralisee par Order Service est
proposee pour coordonner les transactions et les
compensations du processus de commande.

Cette approche facilite le suivi des etapes et des
echecs.

Le choix final et l'integration doivent etre
coordonnes avec les autres membres du groupe.

## Q11 - Saga implementation

Contribution individuelle Shipping :

- transaction.atomic()
- select_for_update()
- Validation des transitions de statut.
- Compensation idempotente.
- Tests sequentiels et concurrents.

La compensation locale est implementee et validee.

La Saga distribuee complete reste a integrer et
a valider collectivement.

## Q12 - CQRS and cross-database queries

Les jointures directes entre les bases des
microservices introduisent un couplage important.

CQRS separe les operations d'ecriture et de lecture.

Les microservices publient des evenements.
Un consumer met a jour un read model dedie.

Informations proposees pour le dashboard :

- Nombre total d'utilisateurs.
- Nombre d'utilisateurs par role.
- Nombre d'expeditions.
- Expeditions par statut.
- Nombre d'expeditions annulees.
- Delais de traitement des expeditions.

## Q13 - Kafka event publication

Image Kafka : apache/kafka:4.4.0

Topics :

- auth-events
- shipping-events

Auth publie UserCreated apres inscription validee.

Shipping publie ShipmentCreated apres creation REST
ou traitement de PaymentCompleted.

Shipping publie ShipmentUpdated apres une transition
de statut validee.

La publication est declenchee par transaction.on_commit.

Aucun evenement n'est publie pour :

- Une lecture GET.
- Une operation invalide.
- Une creation en double.
- Une compensation repetee sans modification.
- Une transaction annulee.

Les operations de suppression et de modification
utilisateur ne sont pas exposees par les endpoints
actuels et ne disposent pas de producers dedies.

## Q14 - CQRS read model

Architecture collective proposee :

Microservices -> Kafka -> Consumer -> Read Database
-> Dashboard REST API

Le consumer doit dedupliquer les evenements par eventId
et mettre a jour les projections transactionnellement.

Les offsets doivent etre confirmes apres persistance
de la projection.

Un endpoint GET /api/dashboard est propose.

Le consumer, la base de lecture et l'endpoint
restent a implementer ou a integrer collectivement.

Les donnees historiques necessitent un backfill.

## Limitations

- PostgreSQL et Kafka mono-instance.
- Absence de haute disponibilite des bases.
- Publication Kafka best effort apres commit.
- Absence de Transactional Outbox.
- Livraison exactly-once non garantie.
- Ordre global des publications non garanti.
- Topics crees manuellement.
- IP des upstreams NGINX a actualiser apres rollout.
- Shipping REST sans authentification.
- Serveur Django de developpement.
- Kafka PLAINTEXT dans le cluster local.
- Saga et CQRS collectifs non valides integralement.

## Conclusion

La contribution individuelle Auth et Shipping couvre
la migration PostgreSQL, la compensation locale,
l'idempotence, la publication Kafka et leur validation
dans Kubernetes.
