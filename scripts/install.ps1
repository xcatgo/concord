param(
  [switch]$DryRun
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ConcordRoot = Resolve-Path (Join-Path $ScriptDir "..")
$CodexHome = if ($env:CONCORD_CODEX_HOME) { $env:CONCORD_CODEX_HOME } else { Join-Path $HOME ".codex" }
$ModelsDir = Join-Path $CodexHome "concord"
$ModelsFile = Join-Path $ModelsDir "models.json"
$RuntimeDir = Join-Path $ModelsDir "runtime"
$ManifestFile = Join-Path $ModelsDir "manifest.json"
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

function Convert-ToRelativeManifestPath($Path) {
  $Base = (Resolve-Path $CodexHome).Path.TrimEnd("\", "/") + [System.IO.Path]::DirectorySeparatorChar
  $Full = (Resolve-Path $Path).Path
  $Relative = $Full.Substring($Base.Length)
  return $Relative.Replace("\", "/")
}

function Get-RelativePathCompat($Base, $Path) {
  $BaseFull = (Resolve-Path $Base).Path.TrimEnd("\", "/") + [System.IO.Path]::DirectorySeparatorChar
  $PathFull = (Resolve-Path $Path).Path
  return $PathFull.Substring($BaseFull.Length).Replace("\", "/")
}

function Get-OwnedManifestFiles() {
  $Owned = New-Object System.Collections.Generic.List[string]
  $Trees = @(
    @("agents", "agents", @()),
    @("skills", "skills", @()),
    @("commands", "commands", @()),
    @("references", "references", @("review-standards.md")),
    @("runtime", "concord/runtime", @())
  )
  foreach ($Tree in $Trees) {
    $Source = Join-Path $ConcordRoot $Tree[0]
    $TargetPrefix = $Tree[1]
    $ExcludedNames = [string[]]$Tree[2]
    if (-not (Test-Path -LiteralPath $Source -PathType Container)) {
      continue
    }
    foreach ($Item in Get-ChildItem -LiteralPath $Source -File -Recurse -Force) {
      if ($ExcludedNames -contains $Item.Name) {
        continue
      }
      $RelativeToSource = Get-RelativePathCompat $Source $Item.FullName
      $Owned.Add("$TargetPrefix/$RelativeToSource")
    }
  }
  return [string[]]$Owned
}

function Test-SafeManifestPath($RelativePath) {
  if ([System.IO.Path]::IsPathRooted($RelativePath)) {
    return $false
  }
  $Parts = $RelativePath.Replace("\", "/").Split("/")
  if ($Parts -contains "..") {
    return $false
  }
  if ($Parts[0] -eq "usr") {
    return $false
  }
  if ($RelativePath.Replace("\", "/") -eq "concord/models.json") {
    return $false
  }
  if ($RelativePath.Replace("\", "/") -eq "concord/config.json") {
    return $false
  }
  if ($RelativePath.Replace("\", "/") -eq "references/review-standards.md") {
    return $false
  }
  return $true
}

function Remove-ObsoleteOwnedFiles([string[]]$NewFiles) {
  if (-not (Test-Path -LiteralPath $ManifestFile -PathType Leaf)) {
    return
  }
  $Manifest = Get-Content -Raw -Encoding utf8 $ManifestFile | ConvertFrom-Json
  $Previous = @($Manifest.files)
  $NewSet = @{}
  foreach ($File in $NewFiles) {
    $NewSet[$File] = $true
  }
  foreach ($File in $Previous) {
    if ($NewSet.ContainsKey($File)) {
      continue
    }
    if (-not (Test-SafeManifestPath $File)) {
      Write-Host "  [KEEP] protected manifest path $File"
      continue
    }
    $Target = Join-Path $CodexHome $File
    if ($DryRun) {
      Write-Host "  [DRY] remove obsolete owned file $Target"
    } elseif (Test-Path -LiteralPath $Target -PathType Leaf) {
      Remove-Item -LiteralPath $Target -Force
      Write-Host "  [OK] removed obsolete owned file $Target"
    }
  }
}

function Write-Manifest([string[]]$Files) {
  $Payload = @{
    version = 1
    installed_at = (Get-Date).ToUniversalTime().ToString("o")
    files = @($Files | Sort-Object)
  }
  if ($DryRun) {
    Write-Host "  [DRY] write manifest $ManifestFile"
    return
  }
  Ensure-Directory $ModelsDir
  $Payload | ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8 $ManifestFile
  Write-Host "  [OK] manifest -> $ManifestFile"
}

function Remove-LegacyEntrypoints() {
  $LegacyAgents = @(
    "planner.toml",
    "plan-reviewer.toml",
    "implementer.toml",
    "code-reviewer.toml",
    "summarizer.toml"
  )
  foreach ($Name in $LegacyAgents) {
    $Path = Join-Path (Join-Path $CodexHome "agents") $Name
    if ($DryRun) {
      Write-Host "  [DRY] remove legacy agent $Path"
    } elseif (Test-Path -LiteralPath $Path -PathType Leaf) {
      Remove-Item -LiteralPath $Path -Force
      Write-Host "  [OK] removed legacy agent $Path"
    }
  }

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
$OwnedFiles = Get-OwnedManifestFiles
Remove-ObsoleteOwnedFiles $OwnedFiles
Copy-ConcordTree (Join-Path $ConcordRoot "agents")     (Join-Path $CodexHome "agents")     "agents"
Copy-ConcordTree (Join-Path $ConcordRoot "skills")     (Join-Path $CodexHome "skills")     "skills"
Copy-ConcordTree (Join-Path $ConcordRoot "commands")   (Join-Path $CodexHome "commands")   "commands"
Copy-ConcordTree (Join-Path $ConcordRoot "references") (Join-Path $CodexHome "references") "references" @("review-standards.md")
Copy-ConcordTree (Join-Path $ConcordRoot "usr")        (Join-Path $CodexHome "usr")        "usr templates"
Copy-ConcordTree (Join-Path $ConcordRoot "runtime")    $RuntimeDir                         "runtime"

Write-Step "[2/4] Remove legacy split entrypoints..."
Remove-LegacyEntrypoints

Write-Step "[3/4] Install default Concord configuration..."
Ensure-Directory $ModelsDir
if ($DryRun) {
  Write-Host "  [DRY] create $ModelsFile if missing"
} elseif (Test-Path -LiteralPath $ModelsFile -PathType Leaf) {
  Write-Host "  [KEEP] $ModelsFile"
} else {
  Copy-Item -LiteralPath (Join-Path $ConcordRoot "references\codex-model-routing.json") -Destination $ModelsFile
  Write-Host "  [OK] model routing -> $ModelsFile"
}
Write-Manifest $OwnedFiles

Write-Step "[4/4] Enable Codex multi-agent support..."
Enable-MultiAgent

Write-Host ""
Write-Host "=================================================="
Write-Host "  Install complete. Restart Codex to load Concord."
Write-Host "  After restart, Codex should show concord and install-concord entrypoints."
Write-Host "=================================================="
