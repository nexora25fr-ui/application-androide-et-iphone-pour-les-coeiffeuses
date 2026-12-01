# Synchronise le dossier courant du PC avec le dépôt GitHub du Carnet du salon,
# puis le garde à jour tout seul (toutes les 5 minutes) grâce à une tâche planifiée Windows.
#
# Usage : ouvrir PowerShell dans le dossier « NEXORA COIFFURES » (barre d'adresse de
# l'Explorateur -> taper powershell -> Entrée), puis coller :
#   irm https://raw.githubusercontent.com/nexora25fr-ui/application-androide-et-iphone-pour-les-coeiffeuses/main/outils/synchro-pc.ps1 | iex
#
# Sans risque pour vos fichiers : Git refuse d'écraser un fichier qui existe déjà dans le dossier,
# et la mise à jour automatique (pull --ff-only) s'arrête au lieu d'écraser une modification locale.
# Pour arrêter la mise à jour automatique : Unregister-ScheduledTask -TaskName "Synchro GitHub - NEXORA COIFFURES"

& {
  $depot    = 'https://github.com/nexora25fr-ui/application-androide-et-iphone-pour-les-coeiffeuses.git'
  $dossier  = (Get-Location).Path
  $nomTache = 'Synchro GitHub - ' + (Split-Path $dossier -Leaf)

  Write-Host ''
  Write-Host "Dossier à synchroniser : $dossier" -ForegroundColor Cyan
  $reponse = Read-Host 'Est-ce bien le dossier du Carnet du salon ? (O/N)'
  if ($reponse -notmatch '^[oOyY]') {
    Write-Host 'Rien n''a été fait. Ouvrez PowerShell dans le bon dossier, puis relancez la commande.'
    return
  }

  # 1. Git doit être installé
  if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host 'Git n''est pas installé : installation en cours (winget)...' -ForegroundColor Yellow
    winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
      Write-Host 'Git n''a pas pu être installé. Installez-le depuis https://git-scm.com/download/win puis relancez la commande.' -ForegroundColor Red
      return
    }
  }
  $git = (Get-Command git).Source

  # 2. Relier le dossier au dépôt GitHub
  Set-Location $dossier
  if (-not (Test-Path (Join-Path $dossier '.git'))) {
    & $git init -q
    & $git symbolic-ref HEAD refs/heads/main
  }
  $lien = (& $git remote get-url origin 2>$null)
  if (-not $lien) {
    & $git remote add origin $depot
  } elseif (($lien -replace '\.git$', '') -ne ($depot -replace '\.git$', '')) {
    Write-Host "Le dossier pointait vers $lien : il pointe maintenant vers le dépôt du Carnet du salon." -ForegroundColor Yellow
    & $git remote set-url origin $depot
  }

  # 3. Récupérer le contenu
  Write-Host 'Téléchargement depuis GitHub...'
  & $git fetch origin main
  if ($LASTEXITCODE -ne 0) {
    Write-Host 'Le téléchargement depuis GitHub a échoué. Vérifiez la connexion Internet, puis relancez.' -ForegroundColor Red
    return
  }
  & $git rev-parse --verify -q HEAD *> $null
  $dejaRempli = ($LASTEXITCODE -eq 0)
  if ($dejaRempli) {
    & $git merge-base HEAD origin/main *> $null
    if ($LASTEXITCODE -ne 0 -and -not (& $git ls-files)) { $dejaRempli = $false }   # historique local vide sans fichier suivi
  }
  if (-not $dejaRempli) {
    & $git checkout -B main origin/main          # dossier pas encore rempli
  } else {
    & $git merge --ff-only origin/main           # dossier déjà rempli : simple mise à jour
  }
  if ($LASTEXITCODE -ne 0) {
    Write-Host 'Git n''a pas pu mettre le dossier à jour (voir le message ci-dessus). Copiez ce message à Claude.' -ForegroundColor Red
    return
  }
  & $git branch -q --set-upstream-to=origin/main main 2>$null

  # 4. Mise à jour automatique toutes les 5 minutes, sans fenêtre (conhost --headless)
  try {
    $action = New-ScheduledTaskAction -Execute 'conhost.exe' -WorkingDirectory $dossier -ErrorAction Stop `
      -Argument ("--headless `"$git`" -C `"$dossier`" pull -q --ff-only origin main")
    $declencheur = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5) -ErrorAction Stop
    $reglages = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
      -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -MultipleInstances IgnoreNew -ErrorAction Stop
    Register-ScheduledTask -TaskName $nomTache -Action $action -Trigger $declencheur -Settings $reglages -Force -ErrorAction Stop `
      -Description "Récupère toutes les 5 minutes les nouveautés du dépôt GitHub dans $dossier" | Out-Null
    $auto = $true
  } catch {
    Write-Host "La mise à jour automatique n'a pas pu être programmée : $($_.Exception.Message)" -ForegroundColor Yellow
    $auto = $false
  }

  Write-Host ''
  Write-Host 'Terminé ! Le dossier contient maintenant :' -ForegroundColor Green
  Get-ChildItem -Name $dossier
  Write-Host ''
  if ($auto) {
    Write-Host "Mise à jour automatique : toutes les 5 minutes (tâche planifiée « $nomTache »)." -ForegroundColor Green
  } else {
    Write-Host 'Pour mettre à jour à la main plus tard : git pull dans ce dossier.'
  }
  Write-Host 'Pour ouvrir l''application : double-cliquez sur www\index.html'
}
