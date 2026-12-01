param(
    [ValidateSet('start', 'setup', 'check')][string]$Action = 'start',
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$DemoArguments
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$pythonCandidates = @(
    (Join-Path $projectRoot '.venv-demo\Scripts\python.exe'),
    (Join-Path $projectRoot '.venv\Scripts\python.exe'),
    'python', 'py'
)
$demoPython = $null
foreach ($candidate in $pythonCandidates) {
    if (-not (Get-Command $candidate -ErrorAction SilentlyContinue)) { continue }
    try {
        & $candidate -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>$null
        if ($LASTEXITCODE -eq 0) { $demoPython = $candidate; break }
    } catch { continue }
}
if (-not $demoPython) { throw 'Install Python 3.10+ and add python to PATH.' }
if ($Action -eq 'setup') {
    $environmentPython = Join-Path $projectRoot '.venv-demo\Scripts\python.exe'
    if ($demoPython -ne $environmentPython) {
        if (Test-Path -LiteralPath (Join-Path $projectRoot '.venv-demo')) {
            throw 'Existing .venv-demo is unavailable. Rename it manually before setup; it has not been deleted.'
        }
        & $demoPython -m venv .venv-demo
        if ($LASTEXITCODE -ne 0) { throw 'Could not create .venv-demo.' }
        $demoPython = $environmentPython
    }
    & $demoPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
    $bundledNode = Join-Path $projectRoot '.tools\node-v22.15.0-win-x64'
    if (Test-Path -LiteralPath (Join-Path $bundledNode 'node.exe')) { $env:PATH = "$bundledNode;$env:PATH" }
    if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw 'Install Node.js 20.19+ or 22.12+ to build the frontend.' }
    Push-Location frontend
    try {
        & npm.cmd ci
        if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
        & npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    } finally { Pop-Location }
    Write-Host 'Setup completed. Run start.bat; normal startup does not install anything.'
    exit 0
}
if ($Action -eq 'check') { $DemoArguments = @('--check') + $DemoArguments }
& $demoPython scripts/run_demo.py @DemoArguments
exit $LASTEXITCODE
