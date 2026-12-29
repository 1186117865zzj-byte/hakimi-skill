param(
    [switch]$Uninstall,
    [switch]$Help,
    [Parameter(Position = 0)]
    [string]$TargetDir
)

$ErrorActionPreference = "Stop"

# Register or unregister this repository's .agents/skills directory in
# ~/.gemini/config/skills.json so the hakimi skill is available globally
# across all local Antigravity workspaces.

function Show-Usage {
    @"
Usage: install-local.ps1 [-Uninstall | --uninstall] [repo_dir]

Options:
  -Uninstall, --uninstall   Remove this repository's .agents/skills entry from ~/.gemini/config/skills.json
  -Help, -h, --help         Show this help message
"@ | Write-Host
}

if ($TargetDir -eq "--uninstall") {
    $Uninstall = $true
    $TargetDir = $null
} elseif ($TargetDir -in @("-h", "--help")) {
    $Help = $true
}

if ($Help) {
    Show-Usage
    exit 0
}

function Write-Utf8NoBom {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Content
    )
    $Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    $Normalized = $Content.TrimEnd("`r", "`n") + "`n"
    [System.IO.File]::WriteAllText($Path, $Normalized, $Utf8NoBom)
}

$RepoUrl = "https://github.com/1186117865zzj-byte/hakimi-skill.git"
$DefaultDir = Join-Path $HOME "hakimi-skill"
$ConfigDir = Join-Path $HOME ".gemini\config"
$ConfigFile = Join-Path $ConfigDir "skills.json"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$CandidateRoot = Split-Path -Parent $ScriptDir

if (-not [string]::IsNullOrWhiteSpace($TargetDir)) {
    $RepoDir = $TargetDir
} elseif (Test-Path (Join-Path $CandidateRoot ".agents\skills\hakimi\SKILL.md")) {
    $RepoDir = $CandidateRoot
} else {
    $RepoDir = $DefaultDir
}

if (-not $Uninstall) {
    if (-not (Test-Path (Join-Path $RepoDir ".agents\skills\hakimi\SKILL.md"))) {
        if (Test-Path (Join-Path $RepoDir ".git")) {
            Write-Host "Updating existing repository in $RepoDir..."
            git -C $RepoDir pull --ff-only
        } else {
            Write-Host "Cloning $RepoUrl into $RepoDir..."
            git clone $RepoUrl $RepoDir
        }
    }
}

if (Test-Path $RepoDir) {
    $RepoDir = (Resolve-Path $RepoDir).Path
}

$SkillsPath = (Join-Path $RepoDir ".agents\skills") -replace "\\", "/"
$HomeNorm = ($HOME -replace "\\", "/").TrimEnd("/")
if ($SkillsPath.StartsWith("$HomeNorm/", [System.StringComparison]::OrdinalIgnoreCase)) {
    $EntryPath = "~/" + $SkillsPath.Substring($HomeNorm.Length + 1)
} else {
    $EntryPath = $SkillsPath
}

if ($Uninstall) {
    if (-not ((Test-Path $ConfigFile) -and ((Get-Item $ConfigFile).Length -gt 0))) {
        Write-Host "No $ConfigFile found; nothing to uninstall."
        exit 0
    }

    $Data = Get-Content -Raw -Encoding UTF8 $ConfigFile | ConvertFrom-Json
    if (-not ($Data.PSObject.Properties.Name -contains "entries") -or $null -eq $Data.entries) {
        Write-Host "$EntryPath was not registered in $ConfigFile"
        exit 0
    }

    $Entries = @($Data.entries)
    $Filtered = @()
    foreach ($Item in $Entries) {
        $ItemPath = if ($null -ne $Item.path) { ($Item.path -replace "\\", "/") } else { "" }
        if (($ItemPath -ine $EntryPath) -and ($ItemPath -ine $SkillsPath)) {
            $Filtered += $Item
        }
    }

    if ($Filtered.Count -ne $Entries.Count) {
        $Data.entries = @($Filtered)
        $Json = $Data | ConvertTo-Json -Depth 10
        Write-Utf8NoBom -Path $ConfigFile -Content $Json
        Write-Host "Removed $EntryPath from $ConfigFile"
    } else {
        Write-Host "$EntryPath was not registered in $ConfigFile"
    }

    Write-Host "Done! Local Antigravity sessions will no longer load the hakimi skill globally."
    exit 0
}

New-Item -ItemType Directory -Force -Path $ConfigDir | Out-Null

if ((Test-Path $ConfigFile) -and ((Get-Item $ConfigFile).Length -gt 0)) {
    $Data = Get-Content -Raw -Encoding UTF8 $ConfigFile | ConvertFrom-Json
} else {
    $Data = [PSCustomObject]@{}
}

if (-not ($Data.PSObject.Properties.Name -contains "entries") -or $null -eq $Data.entries) {
    $Data | Add-Member -NotePropertyName "entries" -NotePropertyValue @() -Force
}

$Entries = @($Data.entries)
$Exists = $false
foreach ($Item in $Entries) {
    $ItemPath = if ($null -ne $Item.path) { ($Item.path -replace "\\", "/") } else { "" }
    if (($ItemPath -ieq $EntryPath) -or ($ItemPath -ieq $SkillsPath)) {
        $Exists = $true
        break
    }
}

if (-not $Exists) {
    $Entries += [PSCustomObject]@{ path = $EntryPath }
    $Data.entries = @($Entries)
    $Json = $Data | ConvertTo-Json -Depth 10
    Write-Utf8NoBom -Path $ConfigFile -Content $Json
    Write-Host "Added $EntryPath to $ConfigFile"
} else {
    Write-Host "$EntryPath is already registered in $ConfigFile"
}

Write-Host "Done! Local Antigravity sessions will now automatically discover the hakimi skill."
