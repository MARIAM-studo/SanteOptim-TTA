$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$backendPort = 8001
$frontendPort = 5175
$runDir = Join-Path $root 'results\run'
New-Item -ItemType Directory -Force $runDir | Out-Null
foreach ($port in @($backendPort,$frontendPort)) {
    $listener = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
    if ($listener) { throw "Port $port déjà utilisé. Arrêtez le service de démonstration avec STOP_SANTEOPTIM.bat ou choisissez un port libre." }
}
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
$npm = 'C:\Program Files\nodejs\npm.cmd'
if (!(Test-Path $python)) { throw "Environnement Python absent: $python" }
if (!(Test-Path (Join-Path $root 'frontend\node_modules'))) { throw 'Dépendances frontend absentes. Lancez npm install depuis frontend.' }
$backend = Start-Process -FilePath $python -ArgumentList @('-m','uvicorn','main:app','--host','127.0.0.1','--port',"$backendPort") -WorkingDirectory (Join-Path $root 'backend') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runDir 'backend.log') -RedirectStandardError (Join-Path $runDir 'backend-error.log')
$env:VITE_API_URL = "http://127.0.0.1:$backendPort"
$frontend = Start-Process -FilePath $npm -ArgumentList @('run','dev','--','--host','127.0.0.1','--port',"$frontendPort") -WorkingDirectory (Join-Path $root 'frontend') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runDir 'frontend.log') -RedirectStandardError (Join-Path $runDir 'frontend-error.log')
Set-Content -Path (Join-Path $runDir 'backend.pid') -Value $backend.Id
Set-Content -Path (Join-Path $runDir 'frontend.pid') -Value $frontend.Id
$ready = $false
for ($attempt = 0; $attempt -lt 45; $attempt++) {
    try {
        $apiReady = Invoke-WebRequest "http://127.0.0.1:$backendPort/" -UseBasicParsing -TimeoutSec 2
        $uiReady = Invoke-WebRequest "http://127.0.0.1:$frontendPort/" -UseBasicParsing -TimeoutSec 2
        if ($apiReady.StatusCode -eq 200 -and $uiReady.StatusCode -eq 200) { $ready = $true; break }
    } catch { Start-Sleep -Seconds 1 }
}
if (!$ready) { throw "Les processus ont démarré, mais l'API/UI ne répondent pas. Consulter les journaux sous results\run\ et STOP_SANTEOPTIM.bat." }
Write-Host "SantéOptim-TTA démarré. UI: http://127.0.0.1:$frontendPort · API: http://127.0.0.1:$backendPort/docs"
