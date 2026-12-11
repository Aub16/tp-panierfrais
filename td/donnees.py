"""Données de PanierFrais, générées avec une graine fixe : tout le monde a exactement les mêmes.

Chaque produit porte des « thèmes » (par exemple raclette, soupe) : ils ne servent qu'à construire
la vérité de référence des recherches (eval) et les habitudes d'achat des clients.
"""
import random
from datetime import datetime, timedelta

GRAINE = 2028
N_PRODUITS, N_CLIENTS, N_PRODUCTEURS, N_COMMANDES, N_AVIS = 20_000, 5_000, 200, 40_000, 60_000

MARQUES = ["Ferme des Saules", "Ferme du Moulin", "Les Prés Fleuris", "Le Clos Martin", "Domaine des Combes",
           "La Bergerie", "Les Vergers d'Alix", "Ferme Lacoste", "Le Rucher Blanc", "Mas des Oliviers",
           "Ferme de la Source", "Les Jardins de Léa"]
VILLES = [("Paris", "France"), ("Lyon", "France"), ("Lille", "France"), ("Nantes", "France"), ("Bordeaux", "France"),
          ("Toulouse", "France"), ("Rennes", "France"), ("Grenoble", "France"), ("Strasbourg", "France"),
          ("Montpellier", "France"), ("Marseille", "France"), ("Nice", "France"), ("Dijon", "France"),
          ("Bruxelles", "Belgique"), ("Liège", "Belgique"), ("Namur", "Belgique"), ("Genève", "Suisse"),
          ("Lausanne", "Suisse"), ("Fribourg", "Suisse"), ("Luxembourg", "Luxembourg"), ("Annecy", "France"),
          ("Chambéry", "France"), ("Angers", "France"), ("Tours", "France"), ("Brest", "France")]
ORIGINES = ["Savoie", "Jura", "Bretagne", "Normandie", "Provence", "Auvergne", "Alsace", "Périgord", "Val de Loire"]


def _ch(r, l):
    return l[r.randrange(len(l))]


# ---------------------------------------------------------------- familles de produits
# Chaque famille rend (catégorie, nom, description, attributs, thèmes, prix de base).

def _cremerie(r):
    t = _ch(r, ["fromage", "fromage", "fromage", "yaourt", "beurre"])
    bio = r.random() < 0.4
    attrs = {"type": t, "bio": bio, "origine": _ch(r, ORIGINES)}
    if t == "fromage":
        sorte = _ch(r, ["raclette", "comté", "chèvre frais", "tomme", "bleu", "camembert"])
        lait = "chèvre" if sorte == "chèvre frais" else ("brebis" if sorte == "tomme" and r.random() < 0.5 else "vache")
        mois = {"raclette": 3, "comté": r.choice([6, 12, 18, 24]), "chèvre frais": 0, "tomme": r.choice([2, 4, 6]),
                "bleu": r.choice([2, 3]), "camembert": 1}[sorte]
        cru = sorte == "comté" or r.random() < 0.5
        nom, desc = {
            "raclette": ("Fromage à raclette", "Fromage à raclette au lait de vache, il fond de façon onctueuse : "
                                               "un classique des soirées d'hiver entre amis."),
            "comté": ("Comté", f"Comté affiné {mois} mois, notes de noisette et de beurre."),
            "chèvre frais": ("Fromage de chèvre frais", "Petit chèvre frais, doux et crémeux, à tartiner ou en salade."),
            "tomme": (f"Tomme de {lait}", f"Tomme de {lait} affinée {mois} mois en cave, croûte naturelle."),
            "bleu": ("Fromage bleu", "Fromage à pâte persillée, puissant, à fondre dans une sauce."),
            "camembert": ("Camembert", "Camembert moulé à la louche, cœur coulant."),
        }[sorte]
        if cru:
            desc += " Au lait cru."
        attrs.update({"sorte": sorte, "lait": lait, "affinage_mois": mois, "au_lait_cru": cru,
                      "poids_g": r.choice([200, 250, 500, 1000])})
        themes = ["fromage", f"fromage-{sorte.split()[0]}"] + (["raclette"] if sorte == "raclette" else ["plateau"])
        base = 8
    else:
        nom, desc = ("Yaourts fermiers", "Yaourts fermiers au lait entier, par quatre.") if t == "yaourt" \
            else ("Beurre de baratte", "Beurre de baratte demi-sel, au lait de la ferme.")
        attrs["poids_g"] = 500 if t == "yaourt" else 250
        themes, base = ["laitier", "petit-dejeuner"], 4
    if bio:
        desc += " Bio."
    return "crèmerie", nom, desc, attrs, themes, base


def _fruits_legumes(r):
    t = _ch(r, ["pommes", "poires", "tomates", "carottes", "pommes de terre", "courge butternut", "poireaux", "fraises"])
    bio = r.random() < 0.45
    variete = {"pommes": _ch(r, ["Reinette", "Gala", "Golden", "Belchard"]), "pommes de terre": _ch(r, ["Charlotte", "Ratte", "Amandine"]),
               "tomates": _ch(r, ["cœur de bœuf", "Marmande", "cerise"])}.get(t)
    desc, themes = {
        "pommes": (f"Pommes {variete} du verger, croquantes et juteuses.", ["fruit", "compote"]),
        "poires": ("Poires Williams fondantes, cueillies à maturité.", ["fruit", "compote"]),
        "tomates": (f"Tomates {variete} de plein champ, mûries au soleil, pour les salades d'été.", ["legume", "salade-ete"]),
        "carottes": ("Carottes des sables, sucrées, en botte.", ["legume", "soupe"]),
        "pommes de terre": (f"Pommes de terre {variete} à chair ferme, parfaites cuites à la vapeur avec un fromage fondu.",
                            ["legume", "raclette"]),
        "courge butternut": ("Courge butternut à la chair douce, idéale en velouté.", ["legume", "soupe"]),
        "poireaux": ("Poireaux de pleine terre, pour une fondue ou un potage.", ["legume", "soupe"]),
        "fraises": ("Fraises gariguettes parfumées, cueillies le matin.", ["fruit", "dessert-fruit"]),
    }[t]
    attrs = {"type": t, "bio": bio, "origine": _ch(r, ORIGINES), "poids_g": r.choice([500, 1000, 2000])}
    if variete:
        attrs["variete"] = variete
    if bio:
        desc += " Bio."
    return "fruits et légumes", t.capitalize(), desc, attrs, themes, 3.5


def _boucherie(r):
    t = _ch(r, ["jambon cru", "rosette", "côte de bœuf", "saucisses", "poulet fermier", "terrine de campagne"])
    desc, themes = {
        "jambon cru": ("Jambon cru affiné douze mois, tranché finement ; il accompagne le fromage fondu.",
                       ["charcuterie", "raclette"]),
        "rosette": ("Rosette pur porc, séchée lentement, à trancher.", ["charcuterie", "raclette", "apero"]),
        "côte de bœuf": ("Côte de bœuf maturée, persillée, à griller sur la braise.", ["viande", "barbecue"]),
        "saucisses": ("Saucisses artisanales aux herbes, pour la plancha ou le gril.", ["viande", "barbecue"]),
        "poulet fermier": ("Poulet fermier élevé en plein air, à rôtir le dimanche.", ["viande", "volaille"]),
        "terrine de campagne": ("Terrine de campagne au poivre, en bocal.", ["charcuterie", "apero"]),
    }[t]
    attrs = {"type": t, "elevage": _ch(r, ["plein air", "label rouge", "bio"]), "poids_g": r.choice([200, 400, 800, 1500])}
    return "boucherie et charcuterie", t.capitalize(), desc, attrs, themes, 14


def _boulangerie(r):
    t = _ch(r, ["pain de campagne", "pain de campagne", "baguette tradition", "brioche", "pain d'épices", "sablés",
                "pain aux céréales"])
    desc, themes = {
        "pain de campagne": ("Pain de campagne au levain, cuit au feu de bois, croûte épaisse.", ["pain"]),
        "baguette tradition": ("Baguette de tradition à la farine du moulin voisin.", ["pain"]),
        "brioche": ("Brioche pur beurre, moelleuse, pour le petit-déjeuner du dimanche.", ["viennoiserie", "petit-dejeuner", "gouter"]),
        "pain d'épices": ("Pain d'épices au miel de la ferme.", ["gouter", "petit-dejeuner"]),
        "sablés": ("Sablés au beurre, croquants, en sachet.", ["gouter"]),
        "pain aux céréales": ("Pain aux graines de lin, de tournesol et de sésame.", ["pain"]),
    }[t]
    attrs = {"type": t, "farine": _ch(r, ["blé", "seigle", "épeautre"]), "levain": r.random() < 0.6,
             "poids_g": r.choice([250, 400, 500, 1000])}
    return "boulangerie", t.capitalize(), desc, attrs, themes, 4


def _epicerie(r):
    t = _ch(r, ["miel", "miel", "confiture", "huile d'olive", "lentilles vertes", "pois chiches", "farine",
                "pâtes artisanales"])
    bio = r.random() < 0.4
    attrs = {"type": t, "bio": bio, "poids_g": r.choice([250, 500, 1000])}
    if t == "miel":
        fleur = _ch(r, ["lavande", "acacia", "châtaignier", "montagne"])
        attrs["fleur"] = fleur
        desc = f"Miel de {fleur} récolté par l'apiculteur, {_ch(r, ['crémeux', 'liquide'])}."
        nom, themes = f"Miel de {fleur}", ["miel", "petit-dejeuner"] + (["miel-lavande"] if fleur == "lavande" else [])
    elif t == "confiture":
        fruit = _ch(r, ["fraise", "abricot", "figue"])
        attrs["fruit"] = fruit
        desc, nom = f"Confiture de {fruit} cuite en chaudron, peu sucrée.", f"Confiture de {fruit}"
        themes = ["petit-dejeuner", "gouter"]
    elif t == "farine":
        grain = _ch(r, ["blé", "seigle", "épeautre", "sarrasin"])
        attrs["grain"] = grain
        desc, nom, themes = f"Farine de {grain} moulue sur meule de pierre.", f"Farine de {grain}", ["farine"]
    else:
        desc, themes = {"huile d'olive": ("Huile d'olive vierge extra, première pression à froid.", ["huile"]),
                        "lentilles vertes": ("Lentilles vertes de pays, riches en protéines, cuisson rapide.", ["legumineuse"]),
                        "pois chiches": ("Pois chiches secs, pour le houmous ou un curry végétarien.", ["legumineuse"]),
                        "pâtes artisanales": ("Pâtes artisanales au blé dur, séchées lentement.", ["pates"])}[t]
        nom = t.capitalize()
        if t == "huile d'olive":
            attrs["contenance_cl"] = r.choice([50, 75, 100])
    if bio:
        desc += " Bio."
    return "épicerie", nom, desc, attrs, themes, 7


def _boissons(r):
    t = _ch(r, ["jus de pomme", "jus de pomme", "cidre", "bière artisanale", "vin rouge", "sirop", "tisane"])
    attrs = {"type": t, "contenance_cl": r.choice([33, 75, 100]) if t != "tisane" else None, "bio": r.random() < 0.3}
    if attrs["contenance_cl"] is None:
        del attrs["contenance_cl"]
    if t in ("cidre", "bière artisanale", "vin rouge"):
        attrs["degre"] = {"cidre": 4.5, "bière artisanale": r.choice([5.0, 6.5]), "vin rouge": 13.0}[t]
    parfum = _ch(r, ["menthe", "citron", "grenadine"])
    desc, themes = {
        "jus de pomme": ("Pur jus de pomme pressé à la ferme, sans sucre ajouté.", ["sans-alcool"]),
        "cidre": (f"Cidre {_ch(r, ['brut', 'doux'])} fermier, fines bulles.", ["alcool", "apero"]),
        "bière artisanale": ("Bière blonde artisanale brassée au village, houblon local.", ["alcool", "apero"]),
        "vin rouge": ("Vin rouge du domaine, fruité, à boire sur la viande grillée.", ["alcool", "barbecue"]),
        "sirop": (f"Sirop de {parfum} artisanal, à allonger d'eau fraîche.", ["sans-alcool", "gouter"]),
        "tisane": ("Tisane de verveine et de tilleul cultivés à la ferme, pour finir la journée en douceur.",
                   ["sans-alcool", "boisson-soir"]),
    }[t]
    nom = f"Sirop de {parfum}" if t == "sirop" else t.capitalize()
    return "boissons", nom, desc, attrs, ["boisson"] + themes, 6


def _paniers(r):
    t = _ch(r, ["œufs", "œufs", "panier garni", "colis de légumes"])
    if t == "œufs":
        n = r.choice([6, 12])
        desc, themes, attrs = f"Boîte de {n} œufs de poules élevées en plein air.", ["oeufs", "petit-dejeuner"], {"type": t, "nombre": n}
        nom = f"Œufs fermiers par {n}"
    elif t == "panier garni":
        desc, themes, attrs = ("Panier garni de produits de la ferme : terrine, confiture et biscuits, à offrir.",
                               ["cadeau"], {"type": t, "poids_g": 2000})
        nom = "Panier garni"
    else:
        desc, themes, attrs = ("Colis de légumes de saison pour la semaine, composé selon la récolte.",
                               ["legume", "soupe"], {"type": t, "poids_g": r.choice([3000, 5000])})
        nom = "Colis de légumes"
    return "paniers et œufs", nom, desc, attrs, themes, 10


FAMILLES = [(_cremerie, 4), (_fruits_legumes, 4), (_boucherie, 3), (_boulangerie, 3), (_epicerie, 4), (_boissons, 3),
            (_paniers, 2)]


def produits(n=N_PRODUITS, graine=GRAINE):
    r = random.Random(graine)
    poids = [p for _, p in FAMILLES]
    refs = set()
    out = []
    for i in range(1, n + 1):
        f = r.choices([f for f, _ in FAMILLES], poids)[0]
        cat, nom, desc, attrs, themes, base = f(r)
        while True:
            ref = f"{r.choice('ABCDEFGHJKLMNPRSTVXZ')}{r.choice('ABCDEFGHJKLMNPRSTVXZ')}-{r.randint(100, 999)}"
            if ref not in refs:
                refs.add(ref)
                break
        marque = _ch(r, MARQUES)
        out.append({"id": i, "reference": ref, "nom": f"{nom} {marque} {ref}", "categorie": cat,
                    "marque": marque, "prix": round(base * r.uniform(0.5, 2.5), 2), "note": round(r.uniform(2.5, 5), 1),
                    "stock": r.randint(0, 200), "producteur_id": r.randint(1, N_PRODUCTEURS),
                    "description": desc, "attributs": attrs, "themes": themes})
    return out


# ---------------------------------------------------------------- clients, commandes, avis
PROFILS = [["raclette", "charcuterie", "fromage", "apero"],
           ["soupe", "legume", "pain", "oeufs"],
           ["barbecue", "viande", "alcool", "salade-ete"],
           ["petit-dejeuner", "viennoiserie", "miel", "laitier"],
           ["gouter", "dessert-fruit", "sans-alcool", "fruit"],
           ["legumineuse", "huile", "pates", "farine"]]


def clients(n=N_CLIENTS, graine=GRAINE):
    r = random.Random(graine + 1)
    return [{"id": i, "ville": v, "pays": p, "profil": r.randrange(len(PROFILS))}
            for i in range(1, n + 1) for v, p in [_ch(r, VILLES)]]


def producteurs(n=N_PRODUCTEURS, graine=GRAINE):
    r = random.Random(graine + 2)
    return [{"id": i, "nom": f"Producteur {i:03d}", "ville": _ch(r, VILLES)[0]} for i in range(1, n + 1)]


def _par_theme(prods):
    idx = {}
    for p in prods:
        for t in p["themes"]:
            idx.setdefault(t, []).append(p["id"])
    return idx


def _choisir_produit(r, client, idx, n_prod):
    if r.random() < 0.8:
        th = _ch(r, PROFILS[client["profil"]])
        if idx.get(th):
            return _ch(r, idx[th])
    return r.randint(1, n_prod)


def commandes(prods, clis, n=N_COMMANDES, graine=GRAINE):
    """Rend (commandes, lignes)."""
    r = random.Random(graine + 3)
    idx = _par_theme(prods)
    debut = datetime(2026, 1, 1)
    cmds, lignes = [], []
    for i in range(1, n + 1):
        c = _ch(r, clis)
        cmds.append({"id": i, "client_id": c["id"], "cree_le": debut + timedelta(minutes=r.randint(0, 480_000))})
        vus = set()
        for _ in range(r.randint(1, 4)):
            pid = _choisir_produit(r, c, idx, len(prods))
            if pid not in vus:
                vus.add(pid)
                lignes.append({"commande_id": i, "produit_id": pid, "quantite": r.randint(1, 3),
                               "prix": prods[pid - 1]["prix"]})
    return cmds, lignes


def avis(prods, clis, n=N_AVIS, graine=GRAINE):
    r = random.Random(graine + 4)
    textes = ["Très frais.", "Conforme à la description.", "Bon rapport qualité-prix.", "Livraison rapide.",
              "Un peu déçu.", "Je recommande.", "Goût authentique.", "Producteur très sympathique."]
    return [{"id": i, "produit_id": r.randint(1, len(prods)), "client_id": r.randint(1, len(clis)),
             "note": r.randint(1, 5), "texte": _ch(r, textes),
             "cree_le": datetime(2026, 1, 1) + timedelta(minutes=r.randint(0, 480_000))} for i in range(1, n + 1)]


def evenements(n, prods, clis, graine=GRAINE, debut=datetime(2026, 11, 1)):
    """Flux de visites de fiches (client_id, produit_id, visite_le), dans l'ordre du temps ; généré à la demande."""
    r = random.Random(graine + 5)
    idx = _par_theme(prods)
    t = debut
    for _ in range(n):
        t += timedelta(milliseconds=r.randint(1, 400))
        c = clis[min(int(r.paretovariate(1.2)) - 1, len(clis) - 1)] if r.random() < 0.3 else _ch(r, clis)
        yield c["id"], _choisir_produit(r, c, idx, len(prods)), t
