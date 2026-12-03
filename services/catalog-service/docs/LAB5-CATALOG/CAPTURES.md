# Captures à réaliser pour le compte rendu

Les preuves textuelles sont réelles ; aucune capture écran n'est déclarée réalisée.
Ne jamais afficher d'environnement complet, clé ou header Bearer.

1. Branche et périmètre : `git branch --show-current`, `git status --short` ; seule
   la nouvelle arborescence services/catalog-service doit apparaître.
2. Build : ouvrir evidence/maven-package.txt à la synthèse finale : 57 tests,
   zéro échec/erreur/ignoré et BUILD SUCCESS. Montrer les lignes release17.
3. Architecture et contrat : schéma README et table des URLs. Signaler 8088 utilisé
   en raison du conflit8080, sans prétendre à un succès sur8080.
4. Inscription : evidence/http-integration.json, observations register_8082 et
   registry_8082 : statut200 et adresse8082. Pour une démonstration en direct,
   utiliser les commandes de COMMANDS.md sur ses propres instances.
5. Comparaison : observations all_products et product_by_id : mêmes JSON et200,
   sept produits de la démo. Afficher les deux URLs sans secret.
6. Paramètres : combined, sort_price_desc, empty ; tableaux attendus. Puis
   negative_price400 et missing_product404.
7. Sécurité : statuts invalid_bearer_forwarded401 et user_write_refused403 dans la
   preuve ; ne pas afficher ni copier un JWT.
8. Relocalisation : old_address_503, register_relocated, registry_relocated et
   relocated_products ; afficher gateway_unchanged_pid=true, port9192 et200.
9. Kafka : maven-summary.json, ligne du topic UUID dans maven-package.txt, puis
   kafka-observations.json. Ne pas présenter catalog-events comme contenant encore
   huit messages : début8/fin8 signifie intervalle retenu vide.
10. Intégrité : integrity.json et empreintes Gateway/équipes identiques ; état Git
    sans commit/push. Ne pas refaire le LAB4 pour reconstituer des captures.
