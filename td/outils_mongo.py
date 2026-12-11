"""Outils MongoDB fournis : migrer le catalogue depuis PostgreSQL, lire un plan d'exécution."""
from . import connexions as cx


def lignes_pg():
    """Les produits et leurs avis (du plus récent au plus ancien), lus dans PostgreSQL."""
    from psycopg.rows import dict_row
    c = cx.nouvelle_pg()
    with c.cursor(row_factory=dict_row) as cur:
        prods = cur.execute("SELECT * FROM panierfrais.produit ORDER BY id").fetchall()
        avis = {}
        for a in cur.execute("SELECT produit_id, note, texte, cree_le FROM panierfrais.avis ORDER BY produit_id, cree_le DESC"):
            avis.setdefault(a["produit_id"], []).append(a)
    c.close()
    return prods, avis


def migrer(vers_document, collection=None):
    """Remplit la collection catalogue avec vers_document(produit, avis) pour chaque produit."""
    col = collection if collection is not None else cx.mongo().catalogue
    prods, avis = lignes_pg()
    col.drop()
    docs = [vers_document(p, avis.get(p["id"], [])) for p in prods]
    for i in range(0, len(docs), 2000):
        col.insert_many(docs[i:i + 2000])
    return col.count_documents({})


def document_reference(p, avis):
    """La forme de document de référence (celle du corrigé), pour repartir d'un état propre."""
    return {"_id": p["id"], "reference": p["reference"], "nom": p["nom"], "categorie": p["categorie"],
            "prix": float(p["prix"]), "note": float(p["note"]), "stock": p["stock"], "producteur_id": p["producteur_id"],
            "attributs": p["attributs"], "avis_recents": [{"note": a["note"], "texte": a["texte"]} for a in avis[:5]],
            "nb_avis": len(avis)}


def catalogue_pret():
    """Garantit un catalogue MongoDB complet (état de départ de l'étape 3)."""
    col = cx.mongo().catalogue
    if col.count_documents({}) != cx.pg().execute("SELECT count(*) FROM panierfrais.produit").fetchone()[0]:
        migrer(document_reference, col)
    return col


def etapes_plan(explication):
    """Liste des étapes (IXSCAN, FETCH, SORT, COLLSCAN...) du plan gagnant d'un explain()."""
    out = []

    def parcourir(n):
        if isinstance(n, dict):
            if "stage" in n:
                out.append(n["stage"])
            for k in ("inputStage", "queryPlan"):
                if k in n:
                    parcourir(n[k])
            for e in n.get("inputStages", []):
                parcourir(e)

    parcourir(explication.get("queryPlanner", {}).get("winningPlan", {}))
    return out
