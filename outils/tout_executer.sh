#!/usr/bin/env bash
# Exécute les notebooks des étapes données (toutes par défaut), chacune avec ses seules bases :
#
#   bash outils/tout_executer.sh            # étapes 1 à 7
#   bash outils/tout_executer.sh 4 7        # seulement les étapes 4 et 7
#
# Python tourne dans le conteneur « runner » (outils/compose.runner.yml), sur le réseau des bases.
# DOCKER=docker.exe (défaut si « docker » ne répond pas) : Docker Desktop piloté depuis WSL sans intégration WSL.
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ -z "${DOCKER:-}" ]]; then
  if docker version >/dev/null 2>&1; then DOCKER=docker; else DOCKER=docker.exe; fi
fi
dc() { "$DOCKER" compose -f docker-compose.yml -f outils/compose.runner.yml "$@"; }
py() { dc run --rm runner python "$@"; }

services_de() {
  case "$1" in
    1|6) echo "postgres" ;;
    2)   echo "postgres mongo" ;;
    3)   echo "postgres mongo redis" ;;
    4)   echo "cassandra1 cassandra2 cassandra3" ;;
    5)   echo "postgres neo4j" ;;
    7)   echo "postgres redis neo4j cassandra1" ;;
  esac
}

dc build runner
etapes=("$@")
[[ ${#etapes[@]} -eq 0 ]] && etapes=(1 2 3 4 5 6 7)
for n in "${etapes[@]}"; do
  echo "===================== étape $n"
  dc up -d --wait $(services_de "$n")
  case "$n" in 4) ;; 5|7) py -m td.charger tout ;; *) py -m td.charger pg ;; esac
  py -m td.verifier "$n" || true
  py outils/executer_notebook.py "$n"
  dc stop
done
echo "Terminé : mesures dans results/mesures.json"
