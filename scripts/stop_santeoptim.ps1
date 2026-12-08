$ErrorActionPreference = 'SilentlyContinue'
$root = Split-Path -Parent $PSScriptRoot
$runDir = Join-Path $root 'results\run'
$roots = @()
foreach ($name in @('backend.pid','frontend.pid')) {
    $path = Join-Path $runDir $name
    if (Test-Path $path) { $roots += [int](Get-Content $path -Raw) }
}
$all = Get-CimInstance Win32_Process
$kill = [System.Collections.Generic.HashSet[int]]::new()
foreach ($id in $roots) { [void]$kill.Add($id) }
# npm.cmd can detach Vite from its launcher process; also match the project-specific
# command lines on the dedicated demo ports, never all node/python processes.
$backendNeedle = Join-Path $root 'backend\.venv\Scripts\python.exe'
$frontendNeedle = Join-Path $root 'frontend\node_modules'
foreach ($process in $all) {
    if (($process.Name -eq 'python.exe' -and $process.CommandLine -like "*$backendNeedle*" -and $process.CommandLine -like '*--port 8001*') -or
        ($process.Name -eq 'node.exe' -and $process.CommandLine -like "*$frontendNeedle*" -and $process.CommandLine -like '*--port 5175*')) {
        [void]$kill.Add([int]$process.ProcessId)
    }
}
$changed = $true
while ($changed) {
    $changed = $false
    foreach ($process in $all) {
        if ($kill.Contains([int]$process.ParentProcessId) -and !$kill.Contains([int]$process.ProcessId)) {
            [void]$kill.Add([int]$process.ProcessId); $changed = $true
        }
    }
}
foreach ($id in $kill) { Stop-Process -Id $id -Force }
Remove-Item -LiteralPath (Join-Path $runDir 'backend.pid'),(Join-Path $runDir 'frontend.pid') -Force
Write-Host 'Processus SantéOptim-TTA lancés par le script arrêtés.'
