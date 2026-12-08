param([ValidateSet('start', 'stop', 'status')][string]$Action = 'start')
$ErrorActionPreference = 'Stop'
$pythonRuntime = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
if (!(Test-Path -LiteralPath $pythonRuntime)) {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if (!$pythonCommand) { throw 'Python 3 is required. Install Python 3 and retry.' }
    $pythonRuntime = $pythonCommand.Source
}
& $pythonRuntime (Join-Path $PSScriptRoot 'windows_runtime.py') $Action
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
