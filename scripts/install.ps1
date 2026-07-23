param(
  [switch]$DryRun
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ConcordRoot = Resolve-Path (Join-Path $ScriptDir "..")
$CodexHome = Join-Path $HOME ".codex"
$ModelsDir = Join-Path $CodexHome "concord"
$ModelsFile = Join-Path $ModelsDir "models.json"
$ConcordConfigFile = Join-Path $ModelsDir "config.json"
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

function Remove-LegacyEntrypoints() {
  $LegacySkills = @(
    "concord-review",
    "concord-summary",
    "concord-model",
    "concord-list",
    "concord-link",
    "concord-rollback",
    "concord-resolve",
    "concord-decision-test",
    "project-init",
    "triage",
    "review-standard"
  )
  foreach ($Name in $LegacySkills) {
    $Path = Join-Path (Join-Path $CodexHome "skills") $Name
    if ($DryRun) {
      Write-Host "  [DRY] remove legacy skill $Path"
    } elseif (Test-Path -LiteralPath $Path) {
      Remove-Item -LiteralPath $Path -Recurse -Force
      Write-Host "  [OK] removed legacy skill $Path"
    }
  }

  $LegacyCommands = @(
    "concord-review.md",
    "concord-summary.md",
    "concord-model.md",
    "concord-list.md",
    "concord-link.md",
    "concord-rollback.md",
    "concord-resolve.md",
    "concord-decision-test.md"
  )
  foreach ($Name in $LegacyCommands) {
    $Path = Join-Path (Join-Path $CodexHome "commands") $Name
    if ($DryRun) {
      Write-Host "  [DRY] remove legacy command $Path"
    } elseif (Test-Path -LiteralPath $Path) {
      Remove-Item -LiteralPath $Path -Force
      Write-Host "  [OK] removed legacy command $Path"
    }
  }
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

Write-Step "[1/4] Copy Concord Codex components..."
Copy-ConcordTree (Join-Path $ConcordRoot "agents")     (Join-Path $CodexHome "agents")     "agents"
Copy-ConcordTree (Join-Path $ConcordRoot "skills")     (Join-Path $CodexHome "skills")     "skills"
Copy-ConcordTree (Join-Path $ConcordRoot "commands")   (Join-Path $CodexHome "commands")   "commands"
Copy-ConcordTree (Join-Path $ConcordRoot "references") (Join-Path $CodexHome "references") "references" @("review-standards.md")
Copy-ConcordTree (Join-Path $ConcordRoot "usr")        (Join-Path $CodexHome "usr")        "usr templates"

Write-Step "[2/4] Remove legacy split entrypoints..."
Remove-LegacyEntrypoints

Write-Step "[3/4] Install default Concord configuration..."
Ensure-Directory $ModelsDir
if ($DryRun) {
  Write-Host "  [DRY] create $ModelsFile if missing"
  Write-Host "  [DRY] create $ConcordConfigFile if missing"
} elseif (Test-Path -LiteralPath $ModelsFile -PathType Leaf) {
  Write-Host "  [KEEP] $ModelsFile"
} else {
  Copy-Item -LiteralPath (Join-Path $ConcordRoot "references\codex-model-routing.json") -Destination $ModelsFile
  Write-Host "  [OK] model routing -> $ModelsFile"
}
if (-not $DryRun) {
  if (Test-Path -LiteralPath $ConcordConfigFile -PathType Leaf) {
    Write-Host "  [KEEP] $ConcordConfigFile"
  } else {
    Copy-Item -LiteralPath (Join-Path $ConcordRoot "references\concord-config.json") -Destination $ConcordConfigFile
    Write-Host "  [OK] Concord config -> $ConcordConfigFile"
  }
}

Write-Step "[4/4] Enable Codex multi-agent support..."
Enable-MultiAgent

Write-Host ""
Write-Host "=================================================="
Write-Host "  Install complete. Restart Codex to load Concord."
Write-Host "  After restart, Codex should show concord and install-concord entrypoints."
Write-Host "=================================================="
