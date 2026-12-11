# Rapport · Projet TP dirigé PanierFrais

**Étudiant :** aub16

Pour chaque étape : la mesure obtenue (reprise de `results/mesures.json`), la limite constatée, et pourquoi passer à la base suivante. Deux ou trois phrases suffisent ; c'est le raisonnement qui est évalué.

## Les sept étapes

| Étape | Base | Mesure obtenue | Limite constatée | Pourquoi passer à la suivante |
| --- | --- | --- | --- | --- |
| 1 | PostgreSQL | 10 ventes confirmées pour 10 unités et 50 acheteurs (aucune survente). Catalogue en table large : 18 colonnes d'attributs, 77,8 % de cases vides. En EAV, 3 jointures pour 3 critères (3,16 ms, contre 3,72 ms en table large). | Le modèle, pas la vitesse : à 20 000 produits, les deux versions répondent en quelques millisecondes. Mais la table large est surtout vide et demande une colonne de plus (un `ALTER TABLE`) pour chaque nouvelle famille. L'EAV perd les types (`valeur::int`) et coûte une jointure par critère. | Il faut un schéma souple, où chaque produit porte ses propres attributs et se lit d'un bloc : un document MongoDB. PostgreSQL garde ce qu'il fait bien, les commandes et les stocks. |
| 2 | MongoDB | Achat naïf : 39 ventes pour 10 unités ; achat atomique (`update_one` avec `$inc` et condition sur le stock) : 10. Lecture d'une fiche, p95 : 0,571 ms à 1 client, 0,705 ms à 16 clients (28 092 lectures/s). | La latence sous forte charge. Chaque lecture traverse le serveur, l'index et le document alors que la fiche n'a pas changé. Le p95 monte avec le nombre de clients et double à 32 clients (expérience). Les paniers, éphémères, n'ont rien à faire dans le catalogue. | Il faut une lecture en mémoire, sans travail répété pour une donnée qui ne change pas, et une expiration automatique pour les paniers : Redis. |
| 3 | Redis | | | |
| 4 | Cassandra | | | |
| 5 | Neo4j | | | |
| 6 | pgvector | | | |
| 7 | Assemblage | | | |

**Conditions de mesure** :
- Machine : portable Intel Core i9-14900HX, 32 cœurs logiques visibles, 17 Go de mémoire vus par Linux (WSL 2).
- Docker Desktop sous Windows (moteur WSL 2), lancé avec `docker.exe` depuis WSL.
- Python 3.13 exécuté dans un conteneur Linux (`outils/compose.runner.yml`), sur le même réseau Docker que les bases, sans passer par les ports du poste.
- Charge : 16 clients simultanés dans les mesures fournies, jusqu'à 32 dans l'expérience 2. Chaque client est un processus séparé, sur la même machine que les bases.
- Notebooks exécutés d'un bloc (`outils/tout_executer.sh`), une étape à la fois, avec seulement les bases de l'étape. Le navigateur et l'IDE restaient ouverts.

## Mes expériences

**1 · PostgreSQL, EAV avec 1 à 4 critères.** En EAV, la recherche prend 5,0 ms, 3,58 ms, 3,18 ms puis 6,28 ms pour 1, 2, 3 et 4 critères. En table large, elle reste stable autour de 3,7 ms (de 3,60 à 3,76 ms).
- Le temps de l'EAV ne suit pas seulement le nombre de jointures. Chaque critère ajoute une jointure, mais il réduit aussi le résultat : 997, 417, 89 puis 77 produits.
- De 1 à 3 critères, la baisse du nombre de lignes compense le coût des jointures. Au 4ᵉ critère, le résultat ne baisse presque plus (89 → 77) et la 4ᵉ jointure se paie : le temps double.
- La table large teste toutes les conditions sur la même ligne : son coût ne dépend pas du nombre de critères.
- À cette taille, le problème n'est donc pas la vitesse, mais un modèle dont le coût grandit avec chaque critère et qui perd les types.

**2 · MongoDB, montée en charge de 1 à 32 clients.** Le débit grandit presque linéairement : 2 315, 4 791, 9 154, 15 493, 27 048 puis 41 956 lectures/s. Le p95 reste stable jusqu'à 8 clients (0,626 → 0,704 ms), monte à 0,88 ms à 16 clients, puis **double à partir de 32 clients** (1,84 ms).
- À 32 clients, il y a autant de processus clients que de cœurs logiques (32), en plus de `mongod` et de la machine virtuelle de Docker. Ce qui sature, c'est le processeur partagé : les requêtes attendent leur tour, dans le serveur comme dans les files du noyau.
- Chaque lecture refait tout le travail du serveur (protocole, index, document) pour une fiche qui n'a pas changé. Sur un vrai serveur, ce seuil arriverait bien plus tôt, avec le réseau en plus.

## Questions de l'étape 4

- Avec N = 3, quels couples (R, W) garantissent de relire la dernière écriture ?
- Pourquoi `QUORUM` survit-il à la panne d'un nœud, et pas `ALL` ?

## Questions de l'étape 7

- Pourquoi PostgreSQL passe-t-il en premier, et pourquoi l'événement est-il écrit dans la même transaction que la commande ?
- Pendant la panne du graphe, que voit le client avec l'achat direct, et avec l'achat fiable ? Combien de désaccords restent dans chaque cas ?
- Qu'est-ce qui rend chaque effet de `propager()` rejouable ? Que se passerait-il sans cela ?
- Que garantit la boîte d'envoi, et que ne garantit-elle pas ? Pourquoi ne pas faire une seule transaction sur les quatre bases ?

## Architecture finale

Une ligne par donnée de PanierFrais.

| Donnée | Base | Copies | Niveau de garantie | Mesure qui justifie ce choix |
| --- | --- | --- | --- | --- |
| Commandes et stocks | | | | |
| Catalogue produit | | | | |
| Panier | | | | |
| Cache des fiches, meilleures ventes | | | | |
| Historique de navigation | | | | |
| Recommandations | | | | |
| Recherche (mots et sens) | | | | |

**Ce qui casserait d'abord avec cent fois plus d'utilisateurs, et pourquoi :**
