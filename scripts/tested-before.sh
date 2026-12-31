#!/usr/bin/env bash
# ►►► **Hat genau dieser Stand die Prüfungen eben schon bestanden?** ◄◄◄ (deploy.yml, Job «Schon geprüft?»)
#
# Schreibt «tested=true» oder «tested=false» (nach $GITHUB_OUTPUT, sonst nur ins Log). «true» nur, wenn ein Lauf aus DIESEM
# Repository in den letzten 24 Stunden **ganz grün** war, **denselben Inhalt** hatte (Baum-Hash von Git: jede Datei Byte für
# Byte gleich) und **die Tests darin wirklich liefen** – ein Lauf, der sie selbst übersprang, zählt nicht. 24 Stunden, weil
# manche Tests am heutigen Tag hängen. Im Zweifel, auch wenn GitHub nicht antwortet: «false» – dann wird geprüft wie immer.
#
#   scripts/tested-before.sh <owner/repo>        (braucht gh und GH_TOKEN)
set -uo pipefail

repo="${1:?Aufruf: tested-before.sh <owner/repo>}"

say() {
  echo "$2"
  echo "tested=$1"
  [ -z "${GITHUB_OUTPUT:-}" ] || echo "tested=$1" >> "$GITHUB_OUTPUT"
  exit 0
}

tree=$(git rev-parse 'HEAD^{tree}') || say false "Der Stand ist nicht lesbar – geprüft wird wie immer."
since=$(date -u -d '24 hours ago' +%Y-%m-%dT%H:%M:%SZ)
runs=$(gh api "repos/$repo/actions/runs?status=success&created=%3E%3D$since&per_page=100" \
         --jq ".workflow_runs[] | select(.conclusion == \"success\" and .head_commit.tree_id == \"$tree\" and
               (.event == \"push\" or .event == \"workflow_dispatch\")) | .id") \
  || say false "GitHub nennt die Läufe nicht – geprüft wird wie immer."

for run in $runs; do
  ran=$(gh api "repos/$repo/actions/runs/$run/jobs?per_page=100" \
          --jq '[.jobs[] | select((.name | contains("Backend-Tests")) and .conclusion == "success")] | length') || continue
  if [ "${ran:-0}" -gt 0 ]; then
    say true "Derselbe Stand ($tree) bestand die Prüfungen: https://github.com/$repo/actions/runs/$run"
  fi
done
say false "Dieser Stand ($tree) wurde in den letzten 24 Stunden nicht geprüft."
