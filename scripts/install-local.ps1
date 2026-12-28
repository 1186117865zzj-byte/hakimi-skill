$ErrorActionPreference = "Stop"

# Register this repository's .agents/skills directory in ~/.gemini/config/skills.json
# so the hakimi skill is available globally across all local Antigravity workspaces.

$RepoUrl = "https://github.com/1186117865zzj-byte/hakimi-skill.git"
$DefaultDir = Join-Path $HOME "hakimi-skill"
$ConfigDir = Join-Path $HOME ".gemini\config"
$ConfigFile = Join-Path $ConfigDir "skills.json"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$CandidateRoot = Split-Path -Parent $ScriptDir

if (Test-Path (Join-Path $CandidateRoot ".agents\skills\hakimi\SKILL.md")) {
    $RepoDir = $CandidateRoot
} else {
    $RepoDir = if ($args.Count -gt 0) { $args[0] } else { $DefaultDir }
    if (Test-Path (Join-Path $RepoDir ".git")) {
        Write-Host "Updating existing repository in $RepoDir..."
        git -C $RepoDir pull --ff-only
    } else {
        Write-Host "Cloning $RepoUrl into $RepoDir..."
        git clone $RepoUrl $RepoDir
    }
}

$SkillsPath = (Join-Path $RepoDir ".agents\skills") -replace "\\", "/"
$HomeNorm = ($HOME -replace "\\", "/").TrimEnd("/")
if ($SkillsPath.StartsWith("$HomeNorm/")) {
    $EntryPath = "~/" + $SkillsPath.Substring($HomeNorm.Length + 1)
} else {
    $EntryPath = $SkillsPath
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
    if ($Item.path -eq $EntryPath) {
        $Exists = $true
        break
    }
}

if (-not $Exists) {
    $Entries += [PSCustomObject]@{ path = $EntryPath }
    $Data.entries = $Entries
    $Data | ConvertTo-Json -Depth 10 | Set-Content -Encoding UTF8 $ConfigFile
    Write-Host "Added $EntryPath to $ConfigFile"
} else {
    Write-Host "$EntryPath is already registered in $ConfigFile"
}

Write-Host "Done! Local Antigravity sessions will now automatically discover the hakimi skill."
