"""Chargement des données partagées, une fois pour toute la classe (enseignant) :

    python -m td.charger pg       # schéma « panierfrais » de PostgreSQL, en lecture pour tous
    python -m td.charger neo4j    # graphe des achats (étiquettes PF_...)
    python -m td.charger tout

Les étudiants n'ont rien à charger : chaque étape copie ce dont elle a besoin dans leur propre espace.
"""
import json
import sys
import time

from . import connexions as cx
from . import donnees as dn

DDL = """
DROP SCHEMA IF EXISTS panierfrais CASCADE;
CREATE SCHEMA panierfrais;
CREATE TABLE panierfrais.producteur (id int PRIMARY KEY, nom text NOT NULL, ville text NOT NULL);
CREATE TABLE panierfrais.client  (id int PRIMARY KEY, ville text NOT NULL, pays text NOT NULL);
CREATE TABLE panierfrais.produit (
  id int PRIMARY KEY, reference text UNIQUE NOT NULL, nom text NOT NULL, categorie text NOT NULL,
  marque text NOT NULL, prix numeric(10,2) NOT NULL, note numeric(2,1), stock int NOT NULL,
  producteur_id int REFERENCES panierfrais.producteur, description text NOT NULL,
  attributs jsonb NOT NULL, themes text[] NOT NULL,
  doc tsvector GENERATED ALWAYS AS (setweight(to_tsvector('french', nom), 'A') ||
                                    setweight(to_tsvector('french', description), 'B')) STORED);
CREATE TABLE panierfrais.commande (id int PRIMARY KEY, client_id int REFERENCES panierfrais.client, cree_le timestamp NOT NULL);
CREATE TABLE panierfrais.ligne (commande_id int REFERENCES panierfrais.commande, produit_id int REFERENCES panierfrais.produit,
  quantite int NOT NULL, prix numeric(10,2) NOT NULL, PRIMARY KEY (commande_id, produit_id));
CREATE TABLE panierfrais.avis (id int PRIMARY KEY, produit_id int REFERENCES panierfrais.produit,
  client_id int REFERENCES panierfrais.client, note int NOT NULL, texte text, cree_le timestamp NOT NULL);
"""
INDEX = """
CREATE INDEX ON panierfrais.produit USING gin (doc);
CREATE INDEX ON panierfrais.ligne (produit_id);
CREATE INDEX ON panierfrais.commande (client_id);
CREATE INDEX ON panierfrais.avis (produit_id, cree_le DESC);
CREATE VIEW panierfrais.achat AS
  SELECT c.client_id, l.produit_id, sum(l.quantite) AS quantite
  FROM panierfrais.ligne l JOIN panierfrais.commande c ON c.id = l.commande_id GROUP BY 1, 2;
GRANT USAGE ON SCHEMA panierfrais TO PUBLIC;
GRANT SELECT ON ALL TABLES IN SCHEMA panierfrais TO PUBLIC;
ANALYZE;
"""


def _copier(conn, table, colonnes, lignes):
    with conn.cursor().copy(f"COPY panierfrais.{table} ({', '.join(colonnes)}) FROM STDIN") as cp:
        for l in lignes:
            cp.write_row([l[c] if not isinstance(l[c], (dict, list)) or c == "themes" else json.dumps(l[c], ensure_ascii=False)
                          for c in colonnes])


def generer():
    t = time.perf_counter()
    prods = dn.produits()
    clis = dn.clients()
    vends = dn.producteurs()
    cmds, lignes = dn.commandes(prods, clis)
    avs = dn.avis(prods, clis)
    print(f"  données générées en {time.perf_counter() - t:.1f} s")
    return prods, clis, vends, cmds, lignes, avs


def charger_pg(donnees=None):
    prods, clis, vends, cmds, lignes, avs = donnees or generer()
    import psycopg
    with psycopg.connect(cx.PG_DSN, autocommit=True) as c:
        try:
            c.execute("CREATE EXTENSION IF NOT EXISTS vector")      # pgvector, pour l'étape 6
        except Exception as e:
            print("  pgvector indisponible :", str(e).splitlines()[0])
        c.execute(DDL)
        _copier(c, "producteur", ["id", "nom", "ville"], vends)
        _copier(c, "client", ["id", "ville", "pays"], clis)
        _copier(c, "produit", ["id", "reference", "nom", "categorie", "marque", "prix", "note", "stock", "producteur_id",
                               "description", "attributs", "themes"], prods)
        _copier(c, "commande", ["id", "client_id", "cree_le"], cmds)
        _copier(c, "ligne", ["commande_id", "produit_id", "quantite", "prix"], lignes)
        _copier(c, "avis", ["id", "produit_id", "client_id", "note", "texte", "cree_le"], avs)
        c.execute(INDEX)
    print(f"✔ PostgreSQL : {len(prods)} produits, {len(clis)} clients, {len(cmds)} commandes, {len(lignes)} lignes, {len(avs)} avis")


def charger_neo4j(donnees=None):
    prods, clis, _, cmds, lignes, _ = donnees or generer()
    client_de = {c["id"]: c["client_id"] for c in cmds}
    achats = {}
    for l in lignes:
        k = (client_de[l["commande_id"]], l["produit_id"])
        achats[k] = achats.get(k, 0) + l["quantite"]
    d = cx.neo4j()

    def lots(seq, n=5000):
        seq = list(seq)
        for i in range(0, len(seq), n):
            yield seq[i:i + n]

    with d.session() as s:
        s.run("MATCH (n) WHERE n:PF_Client OR n:PF_Produit DETACH DELETE n")
        s.run("CREATE CONSTRAINT pf_client IF NOT EXISTS FOR (c:PF_Client) REQUIRE c.id IS UNIQUE")
        s.run("CREATE CONSTRAINT pf_produit IF NOT EXISTS FOR (p:PF_Produit) REQUIRE p.id IS UNIQUE")
        for lot in lots({"id": c["id"], "ville": c["ville"]} for c in clis):
            s.run("UNWIND $l AS x CREATE (:PF_Client {id: x.id, ville: x.ville})", l=lot)
        for lot in lots({"id": p["id"], "nom": p["nom"], "categorie": p["categorie"], "reference": p["reference"]} for p in prods):
            s.run("UNWIND $l AS x CREATE (:PF_Produit {id: x.id, nom: x.nom, categorie: x.categorie, reference: x.reference})", l=lot)
        for lot in lots({"c": c, "p": p, "q": q} for (c, p), q in achats.items()):
            s.run("UNWIND $l AS x MATCH (c:PF_Client {id: x.c}), (p:PF_Produit {id: x.p}) "
                  "CREATE (c)-[:A_COMMANDE {quantite: x.q}]->(p)", l=lot)
    print(f"✔ Neo4j : {len(clis)} clients, {len(prods)} produits, {len(achats)} relations A_COMMANDE")


def main(args):
    quoi = args[0] if args else "tout"
    data = generer()
    if quoi in ("pg", "tout"):
        charger_pg(data)
    if quoi in ("neo4j", "tout"):
        charger_neo4j(data)


if __name__ == "__main__":
    main(sys.argv[1:])
