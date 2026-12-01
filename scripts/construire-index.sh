#!/usr/bin/env bash
# Régénère index.html (version autonome, à ouvrir directement dans un navigateur)
# à partir de app/carnet-salon.html (la version publiée sur Claude).
# À relancer après chaque modification de app/carnet-salon.html.
set -euo pipefail
cd "$(dirname "$0")/.."
{
  cat <<'HEAD'
<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#5a1846">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Carnet">
<style>:root{padding-top:env(safe-area-inset-top,0px)}body{margin:0}[hidden]{display:none!important}</style>
</head>
<body>
HEAD
  cat app/carnet-salon.html
  printf '\n</body>\n</html>\n'
} > index.html
echo "index.html régénéré."
