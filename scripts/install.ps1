param(
  [switch]$DryRun
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ConcordRoot = Resolve-Path (Join-Path $ScriptDir "..")
$CodexHome = Join-Path $HOME ".codex"
$ModelsDir = Join-Path $CodexHome "concord"
$ModelsFile = Join-Path $ModelsDir "models.toml"
$ConfigFile = Join-Path $CodexHome "config.toml"

function Write-Step($Message) {
  Write-Host ""
  Write-Host $Message
}

function Ensure-Directory($Path) {
  if ($DryRun) {
    Write-Host "  [DRY] mkdir $Path"
    return
  }
  New-Item -ItemType Directory -Force -Path $Path | Out-Null
}

function Copy-ConcordTree($Source, $Destination, $Label, [string[]]$PreserveExistingNames = @()) {
  if (-not (Test-Path -LiteralPath $Source -PathType Container)) {
    Write-Host "  [SKIP] Missing $Label`: $Source"
    return
  }
  Ensure-Directory $Destination
  if ($DryRun) {
    Write-Host "  [DRY] copy $Label -> $Destination"
    return
  }
  foreach ($Item in Get-ChildItem -LiteralPath $Source -Force) {
    $Target = Join-Path $Destination $Item.Name
    if (($PreserveExistingNames -contains $Item.Name) -and (Test-Path -LiteralPath $Target)) {
      Write-Host "  [KEEP] $Target"
      continue
    }
    Copy-Item -LiteralPath $Item.FullName -Destination $Destination -Recurse -Force
  }
  Write-Host "  [OK] $Label -> $Destination"
}

function Find-Python() {
  foreach ($Candidate in @("python", "python3", "py")) {
    $Command = Get-Command $Candidate -ErrorAction SilentlyContinue
    if ($null -ne $Command) {
      return $Command.Source
    }
  }
  throw "Python is required to update Codex config.toml."
}

function Enable-MultiAgent() {
  $Helper = Join-Path $ConcordRoot "scripts\codex_installer_config.py"
  if ($DryRun) {
    Write-Host "  [DRY] backup and enable multi_agent in $ConfigFile"
    return
  }
  Ensure-Directory $CodexHome
  if (Test-Path -LiteralPath $ConfigFile -PathType Leaf) {
    $Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    Copy-Item -LiteralPath $ConfigFile -Destination "$ConfigFile.bak-$Stamp" -Force
    Write-Host "  [OK] backup -> $ConfigFile.bak-$Stamp"
  }
  $Python = Find-Python
  & $Python $Helper $ConfigFile
  if ($LASTEXITCODE -ne 0) {
    throw "Could not enable Codex multi_agent in $ConfigFile"
  }
  Write-Host "  [OK] multi_agent enabled in $ConfigFile"
}

Write-Host "=================================================="
Write-Host " Concord Codex installer (PowerShell)"
Write-Host " Source : $ConcordRoot"
Write-Host " Target : $CodexHome"
Write-Host "=================================================="

Write-Step "[1/3] Copy Concord Codex components..."
Copy-ConcordTree (Join-Path $ConcordRoot "agents")     (Join-Path $CodexHome "agents")     "agents"
Copy-ConcordTree (Join-Path $ConcordRoot "skills")     (Join-Path $CodexHome "skills")     "skills"
Copy-ConcordTree (Join-Path $ConcordRoot "commands")   (Join-Path $CodexHome "commands")   "commands"
Copy-ConcordTree (Join-Path $ConcordRoot "references") (Join-Path $CodexHome "references") "references" @("review-standards.md")
Copy-ConcordTree (Join-Path $ConcordRoot "usr")        (Join-Path $CodexHome "usr")        "usr templates"

Write-Step "[2/3] Install default model routing..."
Ensure-Directory $ModelsDir
if ($DryRun) {
  Write-Host "  [DRY] create $ModelsFile if missing"
} elseif (Test-Path -LiteralPath $ModelsFile -PathType Leaf) {
  Write-Host "  [KEEP] $ModelsFile"
} else {
  Copy-Item -LiteralPath (Join-Path $ConcordRoot "references\codex-model-routing.toml") -Destination $ModelsFile
  Write-Host "  [OK] model routing -> $ModelsFile"
}

Write-Step "[3/3] Enable Codex multi-agent support..."
Enable-MultiAgent

Write-Host ""
Write-Host "=================================================="
Write-Host "  Install complete. Restart Codex to load Concord."
Write-Host "  After restart, / should show /concord /concord-summary /concord-review"
Write-Host "=================================================="
