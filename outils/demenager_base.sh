#!/usr/bin/env bash
# Copie complète d'une base PostgreSQL vers une autre (Render -> Neon), toutes applications
# confondues (NEXORA Coiffure : tables carnet_*, NEXORA Store : les autres).
#
#   ANCIENNE_BASE_URL : adresse externe de la base actuelle (lue seulement, jamais modifiée)
#   NOUVELLE_BASE_URL : adresse de la nouvelle base, qui doit être vide
#   PGRUN             : préfixe pour lancer les outils PostgreSQL (vide = outils installés ;
#                       dans GitHub Actions : une image Docker postgres récente)
#
# Le dépôt est public : rien de ce qui est affiché ne contient de données. On n'affiche que
# des noms de tables, des nombres de lignes et, en cas d'échec, le début du message d'erreur.
set -euo pipefail

: "${ANCIENNE_BASE_URL:?secret ANCIENNE_BASE_URL manquant}"
: "${NOUVELLE_BASE_URL:?secret NOUVELLE_BASE_URL manquant}"
PGRUN=${PGRUN-}
# Neon donne d'abord l'adresse « pooled » (…-pooler.…) : pour une copie complète il faut la
# connexion directe, qui est la même adresse sans « -pooler ».
NOUVELLE_BASE_URL=${NOUVELLE_BASE_URL/-pooler./.}
TRAVAIL=$(mktemp -d)
trap 'rm -rf "$TRAVAIL"' EXIT

sql() { $PGRUN psql "$1" -X -At -v ON_ERROR_STOP=1 -c "$2"; }

COMPTES="select table_name, (xpath('/row/n/text()', query_to_xml(format('select count(*) as n from %I.%I', table_schema, table_name), false, true, '')))[1]::text
         from information_schema.tables where table_schema = 'public' and table_type = 'BASE TABLE' order by 1"

echo "1. Connexion aux deux bases"
region() { printf '%s' "$1" | sed -E 's#^[^@]*@([^/:?]*).*#\1#' | grep -oE '[a-z]{2}-[a-z]+-[0-9]+|oregon|frankfurt|ohio|virginia|singapore' | head -1 || true; }
echo "   ancienne base : région $(region "$ANCIENNE_BASE_URL") ; nouvelle base : région $(region "$NOUVELLE_BASE_URL")"
V_ANC=$(sql "$ANCIENNE_BASE_URL" "show server_version_num") || { echo "::error::Impossible de se connecter à l'ancienne base (vérifiez ANCIENNE_BASE_URL : l'adresse EXTERNE de Render)."; exit 1; }
V_NOU=$(sql "$NOUVELLE_BASE_URL" "show server_version_num") || { echo "::error::Impossible de se connecter à la nouvelle base (vérifiez NOUVELLE_BASE_URL)."; exit 1; }
M_ANC=$((V_ANC / 10000)); M_NOU=$((V_NOU / 10000))
echo "   ancienne base : PostgreSQL $M_ANC ; nouvelle base : PostgreSQL $M_NOU"
if [ "$M_NOU" -lt "$M_ANC" ]; then
  echo "::error::La nouvelle base (PostgreSQL $M_NOU) est plus ancienne que l'actuelle (PostgreSQL $M_ANC). Recréez le projet Neon en PostgreSQL $M_ANC ou plus."
  exit 1
fi

N=$(sql "$NOUVELLE_BASE_URL" "select count(*) from information_schema.tables where table_schema = 'public'")
if [ "$N" != "0" ]; then
  echo "::error::La nouvelle base n'est pas vide ($N tables) : rien n'a été copié. Utilisez une base Neon neuve (ou videz-la)."
  exit 1
fi

echo "2. Lecture de l'ancienne base"
$PGRUN pg_dump "$ANCIENNE_BASE_URL" --no-owner --no-privileges --no-comments --quote-all-identifiers > "$TRAVAIL/base.sql"
if [ "$M_NOU" -lt 17 ]; then sed -i '/^SET transaction_timeout/d' "$TRAVAIL/base.sql"; fi
echo "   $(grep -c '^COPY ' "$TRAVAIL/base.sql" || true) tables lues"

echo "3. Écriture dans la nouvelle base (tout ou rien)"
if ! $PGRUN psql "$NOUVELLE_BASE_URL" -X -q -v ON_ERROR_STOP=1 --single-transaction < "$TRAVAIL/base.sql" > /dev/null 2> "$TRAVAIL/erreurs.txt"; then
  echo "::error::La copie a échoué : la nouvelle base est restée vide, l'ancienne n'a pas bougé."
  grep -o 'ERROR: .*' "$TRAVAIL/erreurs.txt" | head -3 | cut -c1-90 | sed 's/^/   /' || true
  exit 1
fi

echo "4. Vérification, table par table"
sql "$ANCIENNE_BASE_URL" "$COMPTES" > "$TRAVAIL/avant.txt"
sql "$NOUVELLE_BASE_URL" "$COMPTES" > "$TRAVAIL/apres.txt"
RESUME=${GITHUB_STEP_SUMMARY:-/dev/null}
{ echo "| Table | Lignes (Render) | Lignes (Neon) |"; echo "|---|---:|---:|"; } >> "$RESUME"
ECARTS=0
while IFS='|' read -r table avant; do
  apres=$(awk -F'|' -v t="$table" '$1 == t {print $2}' "$TRAVAIL/apres.txt")
  marque="ok"; [ "$apres" = "$avant" ] || { marque="ÉCART"; ECARTS=$((ECARTS + 1)); }
  printf '   %-32s %6s -> %-6s %s\n' "$table" "$avant" "${apres:-absente}" "$marque"
  echo "| $table | $avant | ${apres:-absente} |" >> "$RESUME"
done < "$TRAVAIL/avant.txt"
if [ "$ECARTS" -ne 0 ]; then echo "::error::$ECARTS table(s) différente(s) : ne changez pas encore DATABASE_URL dans Render."; exit 1; fi
echo "Copie terminée et vérifiée : $(wc -l < "$TRAVAIL/avant.txt") tables identiques."
echo "Étape suivante : mettre la nouvelle adresse dans DATABASE_URL de nexora-carnet-salon et de nexora-store (Render)."
