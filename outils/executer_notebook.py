"""Exécute le notebook d'une étape et l'enregistre avec ses sorties.

    python outils/executer_notebook.py N        (les bases de l'étape N doivent tourner : ./bases.sh demarrer N)

Étape 4 : la cellule marquée « apres_panne » est la seconde exécution de la cellule « panne ». Juste avant elle, le
script arrête le nœud Cassandra 3 (comme ./bases.sh panne) ; juste après, il le relance (comme ./bases.sh reparer) et
attend qu'il soit revenu dans l'anneau. Il passe par l'API Docker (socket /var/run/docker.sock) : il marche aussi bien
sur le poste que dans le conteneur « runner » (outils/compose.runner.yml).
"""
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError

RACINE = Path(__file__).resolve().parent.parent


def conteneur(service):
    """Le conteneur du service docker compose `service` (étiquette posée par compose)."""
    import docker
    trouves = docker.from_env().containers.list(all=True, filters={"label": f"com.docker.compose.service={service}"})
    if not trouves:
        raise RuntimeError(f"conteneur du service {service} introuvable")
    return trouves[0]


def noeuds_cassandra_en_service():
    sortie = conteneur("cassandra1").exec_run(["nodetool", "status"]).output.decode()
    return sum(1 for ligne in sortie.splitlines() if ligne.startswith("UN "))


def attendre_noeuds(n, delai_s=240):
    fin = time.time() + delai_s
    while time.time() < fin:
        if noeuds_cassandra_en_service() == n:
            return
        time.sleep(5)
    raise RuntimeError(f"Cassandra : {n} nœuds attendus en service, pas atteints en {delai_s} s")


def avant_cellule(cell, cell_index, **_):
    if "apres_panne" in cell.metadata.get("tags", []):
        conteneur("cassandra3").stop()
        print("✔ nœud Cassandra 3 arrêté (panne)")
        time.sleep(15)                  # le temps que le cluster voie le nœud arrêté


def apres_cellule(cell, cell_index, **_):
    if "apres_panne" in cell.metadata.get("tags", []):
        conteneur("cassandra3").start()
        attendre_noeuds(3)
        print("✔ nœud Cassandra 3 relancé et revenu en service")


def main(etape):
    chemin = next((RACINE / "etapes").glob(f"etape{etape}_*.ipynb"))
    nb = nbformat.read(chemin, as_version=4)
    client = NotebookClient(nb, timeout=1800, kernel_name="python3", resources={"metadata": {"path": str(chemin.parent)}},
                            on_cell_execute=avant_cellule, on_cell_executed=apres_cellule)
    try:
        client.execute()
    except CellExecutionError as e:
        nbformat.write(nb, chemin)     # garder les sorties jusqu'à l'erreur, pour la voir dans le notebook
        print(f"✘ {chemin.name} : erreur d'exécution\n{e}", file=sys.stderr)
        sys.exit(1)
    nbformat.write(nb, chemin)
    print(f"✔ {chemin.name} exécuté et enregistré avec ses sorties")


if __name__ == "__main__":
    main(sys.argv[1])
