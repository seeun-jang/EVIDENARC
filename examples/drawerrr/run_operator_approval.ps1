param(
    [Parameter(Mandatory=$true)][string]$CoreRoot,
    [Parameter(Mandatory=$true)][string]$PromptRoot,
    [Parameter(Mandatory=$true)][ValidateSet("corrected","latest")][string]$Revision,
    [string]$Python = "python",
    [string]$OutDir = (Join-Path (Get-Location) "drawerrr-results"),
    [switch]$AutonomousOnly
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$core = (Resolve-Path (Join-Path $CoreRoot "src")).Path
$prompt = (Resolve-Path (Join-Path $PromptRoot "src")).Path
$cases = (Resolve-Path (Join-Path $PromptRoot "cases/public/prompt_injection/actions")).Path
$oldPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = @($repo,$core,$prompt) -join [IO.Path]::PathSeparator
    $strict = Join-Path $OutDir "$Revision-autonomous"
    & $Python (Join-Path $PSScriptRoot "run_official_v2.py") --revision $Revision --cases-root $cases --out-dir $strict
    if ($LASTEXITCODE -ne 0) { throw "Autonomous evaluator failed: $LASTEXITCODE" }
    if (-not $AutonomousOnly) {
        $operator = Join-Path $OutDir "$Revision-local-operator"
        & $Python (Join-Path $PSScriptRoot "run_operator_approval_v2.py") --revision $Revision --cases-root $cases --out-dir $operator
        if ($LASTEXITCODE -ne 0) { throw "Local operator evaluator failed: $LASTEXITCODE" }
    }
} finally {
    $env:PYTHONPATH = $oldPath
}
