"""Étape 7 · assembler : ce qui est fourni pour le parcours d'achat sur quatre bases.

    preparer_assemblage()     tables neuves dans votre schéma et votre keyspace, clés Redis et relations du graphe effacées
    remplir_panier(c, art)    le panier Redis du client c (et les fiches qu'il a consultées, gardées en cache)
    panne("neo4j")            le graphe ne répond plus tant que dure le bloc « with »
    controler()               compte ce sur quoi les quatre bases ne sont pas d'accord
"""
import json
from collections import defaultdict
from contextlib import contextmanager

from . import connexions as cx
from .mesure import Mesure

DDL_PG = """
DROP TABLE IF EXISTS a_propager, ligne7, commande7, stock7 CASCADE;
CREATE TABLE stock7 (produit_id int PRIMARY KEY, quantite int NOT NULL);
CREATE TABLE commande7 (id serial PRIMARY KEY, client_id int NOT NULL, cree_le timestamptz NOT NULL DEFAULT now());
CREATE TABLE ligne7 (
    commande_id int REFERENCES commande7,
    produit_id  int REFERENCES stock7,
    quantite    int NOT NULL,
    PRIMARY KEY (commande_id, produit_id)
);
CREATE TABLE a_propager (                      -- la boîte d'envoi : un événement par commande, à propager
    id          bigserial PRIMARY KEY,
    commande_id int NOT NULL REFERENCES commande7,
    client_id   int NOT NULL,
    articles    jsonb NOT NULL,                -- [[produit_id, quantite], ...]
    fait        boolean NOT NULL DEFAULT false,
    cree_le     timestamptz NOT NULL DEFAULT now()
);
INSERT INTO stock7 SELECT id, 1000 FROM panierfrais.produit;
"""

DDL_CASSANDRA = """
CREATE TABLE commandes_par_client (
    client_id   int,
    commande_id int,
    produit_id  int,
    quantite    int,
    commande_le   timestamp,
    PRIMARY KEY ((client_id), commande_id, produit_id)
)"""


def preparer_assemblage():
    """Repart d'un état propre : stock7 (1 000 unités par produit), commande7, ligne7 et a_propager dans PostgreSQL ;
    la table commandes_par_client dans Cassandra ; paniers, fiches en cache et classement des ventes effacés dans Redis ;
    les relations A_COMMANDE écrites par cette étape (source = votre login) effacées dans le graphe."""
    c, r, s = cx.pg(), cx.redis(), cx.cassandra()
    c.execute(DDL_PG)
    s.execute("DROP TABLE IF EXISTS commandes_par_client")
    s.execute(DDL_CASSANDRA)
    for motif in ("panier:*", "fiche:*", "ventes", "ventes:*"):
        for k in r.scan_iter(cx.PREFIXE + motif):
            r.delete(k)
    cx.cypher("MATCH ()-[a:A_COMMANDE {source: $login}]->() DELETE a", login=cx.LOGIN)
    print(f"✔ état propre · PostgreSQL : stock7, commande7, ligne7, a_propager · Cassandra : commandes_par_client · "
          f"Redis : {cx.PREFIXE}... vidé · graphe : relations de {cx.LOGIN} effacées")


def remplir_panier(client_id, articles):
    """Met articles (liste de (produit_id, quantite)) dans le panier Redis du client, et garde en cache la fiche de
    chaque produit, comme si le client venait de la consulter (une copie qui deviendra périmée après l'achat)."""
    r = cx.redis()
    cle = f"{cx.PREFIXE}panier:{client_id}"
    r.delete(cle)
    for pid, q in articles:
        r.hset(cle, pid, q)
        r.set(f"{cx.PREFIXE}fiche:{pid}", json.dumps({"id": pid, "consultee_par": client_id}), ex=600)
    r.expire(cle, 30 * 60)


class _GrapheEnPanne:
    """Remplace le pilote Neo4j : toute session échoue, comme si le serveur ne répondait plus."""

    def _erreur(self, *args, **kwargs):
        from neo4j.exceptions import ServiceUnavailable
        raise ServiceUnavailable("Neo4j ne répond pas (panne simulée)")

    session = verify_connectivity = execute_query = _erreur

    def close(self):
        pass


@contextmanager
def panne(base="neo4j"):
    """Dans le bloc « with panne("neo4j"): », toute requête au graphe échoue (cypher() comme neo4j().session())."""
    if base != "neo4j":
        raise ValueError("seule la panne du graphe est simulée : panne(\"neo4j\")")
    avant = cx._cache.get("neo4j")
    cx._cache["neo4j"] = _GrapheEnPanne()
    try:
        yield
    finally:
        if avant is None:
            cx._cache.pop("neo4j", None)
        else:
            cx._cache["neo4j"] = avant


def controler():
    """Compare les quatre bases à PostgreSQL, qui fait foi, et compte les désaccords :

    absentes_cassandra  commandes validées dont une ligne manque dans commandes_par_client ;
    absentes_graphe     commandes validées dont une relation A_COMMANDE manque dans le graphe ;
    en_double_graphe    relations écrites plusieurs fois pour la même commande et le même produit ;
    ventes_fausses      produits dont le score du classement Redis diffère des quantités vendues ;
    fiches_perimees     produits achetés dont la fiche d'avant l'achat est encore en cache ;
    paniers_restants    clients dont la commande est validée mais dont le panier existe encore.
    """
    c, r, s = cx.pg(), cx.redis(), cx.cassandra()
    cmds = c.execute("SELECT id, client_id FROM commande7").fetchall()
    lignes = c.execute("SELECT commande_id, produit_id, quantite FROM ligne7").fetchall()

    vues = set()
    lire = s.prepare("SELECT commande_id, produit_id FROM commandes_par_client WHERE client_id = ?")
    for client in {cl for _, cl in cmds}:
        vues.update((x.commande_id, x.produit_id) for x in s.execute(lire, [client]))

    rel = defaultdict(int)
    for x in cx.cypher("MATCH (:PF_Client)-[a:A_COMMANDE {source: $login}]->(p:PF_Produit) "
                       "RETURN a.commande AS commande, p.id AS produit", login=cx.LOGIN):
        rel[(x["commande"], x["produit"])] += 1

    vendu = defaultdict(int)
    for _, pid, q in lignes:
        vendu[pid] += q
    scores = {int(m): sc for m, sc in r.zrange(f"{cx.PREFIXE}ventes", 0, -1, withscores=True)}

    bilan = Mesure(
        commandes=len(cmds),
        absentes_cassandra=len({cid for cid, pid, _ in lignes if (cid, pid) not in vues}),
        absentes_graphe=len({cid for cid, pid, _ in lignes if rel.get((cid, pid), 0) == 0}),
        en_double_graphe=sum(1 for n in rel.values() if n > 1),
        ventes_fausses=sum(1 for pid in set(vendu) | set(scores) if abs(scores.get(pid, 0) - vendu.get(pid, 0)) > 1e-9),
        fiches_perimees=sum(1 for pid in vendu if r.exists(f"{cx.PREFIXE}fiche:{pid}")),
        paniers_restants=sum(1 for _, cl in cmds if r.exists(f"{cx.PREFIXE}panier:{cl}")),
    )
    bilan["incoherences"] = sum(v for k, v in bilan.items() if k != "commandes")
    return bilan
