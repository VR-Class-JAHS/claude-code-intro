<#
.SYNOPSIS
Copies this private repo's shared files to the public repo as a new branch, after checking them for private details.

.DESCRIPTION
Works from committed files only (by default the private `main`), never from the working folder, and never sends
the private repo's history: the public branch gets one new commit on top of the public `main`.

  1. Takes the files of -Source, minus the paths in private-only.txt, and clears the Unity Cloud IDs in
     ProjectSettings.asset.
  2. Keeps the public repo's own copies of the paths in public-only.txt (its PROGRESS.md and DEVLOG.md).
  3. Scans the result with deny-list.txt. If anything matches, it stops and makes nothing.
  4. Shows what would change in the public repo and, unless -DryRun, makes a branch there (sync-<date>) for you to
     publish and open as a pull request from GitHub Desktop.

The public repo is cloned next to this one (..\vr-physics-lab) the first time.

.EXAMPLE
tools\public-sync\publish-public.ps1 -DryRun
tools\public-sync\publish-public.ps1 -Message "Add the proxy tests"
#>
[CmdletBinding()]
param(
    # Folder of the public repo's local clone. Default: vr-physics-lab next to this repo.
    [string]$PublicRepo,
    # Private branch or commit to publish.
    [string]$Source = 'main',
    # Commit message for the public repo.
    [string]$Message = 'Sync from the private repo',
    # Show what would change without making a branch.
    [switch]$DryRun
)

$ErrorActionPreference = 'Continue'   # native git writes progress to stderr; exit codes are checked instead
$SyncDir = $PSScriptRoot
$PublicUrl = 'https://github.com/JessieRoeder/vr-physics-lab.git'
$ProjectSettings = 'unity-project/ProjectSettings/ProjectSettings.asset'
$UnityYaml = '*.meta', '*.asset', '*.prefab', '*.unity', '*.mat', '*.controller', '*.anim', '*.shadergraph',
             '*.shadersubgraph', '*.preset', '*.lighting', '*.renderTexture', '*.physicMaterial', '*.scenetemplate'

function Find-Git {
    $cmd = Get-Command git -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $desktop = Get-ChildItem "$env:LOCALAPPDATA\GitHubDesktop\app-*\resources\app\git\cmd\git.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName | Select-Object -Last 1
    if ($desktop) { return $desktop.FullName }
    throw 'git not found: install Git, or GitHub Desktop (whose copy this script can use).'
}
$Git = Find-Git

function Invoke-Git {
    param([string]$Repo, [string[]]$GitArgs, [switch]$AllowFail)
    $out = & $Git -C $Repo -c core.quotepath=false @GitArgs 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0 -and -not $AllowFail) {
        throw "git $($GitArgs -join ' ') failed in ${Repo}:`n$($out -join "`n")"
    }
    return $out
}

function Read-List([string]$Name) {
    Get-Content -Encoding UTF8 (Join-Path $SyncDir $Name) |
        ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith('#') }
}

# Removes every index entry under each path (a file or a folder) from the index in $env:GIT_INDEX_FILE.
function Remove-FromIndex([string]$Repo, [string[]]$Paths) {
    foreach ($p in $Paths) {
        $files = @(Invoke-Git $Repo @('ls-files', '--', $p))
        for ($i = 0; $i -lt $files.Count; $i += 50) {
            $chunk = $files[$i..([Math]::Min($i + 49, $files.Count - 1))]
            Invoke-Git $Repo (@('update-index', '--force-remove', '--') + $chunk) | Out-Null
        }
    }
}

# Writes a blob's exact bytes to a file (PowerShell's own redirection would re-encode them).
function Save-Blob([string]$Repo, [string]$Sha, [string]$Path) {
    $psi = New-Object Diagnostics.ProcessStartInfo $Git
    $psi.Arguments = "-C `"$Repo`" cat-file blob $Sha"
    $psi.RedirectStandardOutput = $true
    $psi.UseShellExecute = $false
    $proc = [Diagnostics.Process]::Start($psi)
    $file = [IO.File]::Create($Path)
    try { $proc.StandardOutput.BaseStream.CopyTo($file) } finally { $file.Close() }
    $proc.WaitForExit()
    if ($proc.ExitCode -ne 0) { throw "Couldn't read blob $Sha." }
}

$PrivateRepo = @(Invoke-Git $SyncDir @('rev-parse', '--show-toplevel'))[0]
if (-not $PublicRepo) { $PublicRepo = Join-Path (Split-Path $PrivateRepo -Parent) 'vr-physics-lab' }
$privateOnly = @(Read-List 'private-only.txt')
$publicOnly = @(Read-List 'public-only.txt')

$tmp = Join-Path ([IO.Path]::GetTempPath()) ('public-sync-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $tmp | Out-Null

function Invoke-Publish {
    # 1. Export from the private repo ------------------------------------------------------------------------------
    $srcCommit = @(Invoke-Git $PrivateRepo @('rev-parse', '--verify', "$Source^{commit}"))[0]
    $upstream = @(Invoke-Git $PrivateRepo @('rev-parse', '--verify', '--quiet', "origin/$Source^{commit}") -AllowFail)
    if ($upstream.Count -and $upstream[0] -match '^[0-9a-f]{40}$' -and $upstream[0] -ne $srcCommit) {
        Write-Warning "$Source isn't the same as origin/${Source}. Pull in GitHub Desktop first if merged work is missing."
    }
    Write-Host "Private: $Source ($($srcCommit.Substring(0, 7))) in $PrivateRepo"

    $env:GIT_INDEX_FILE = Join-Path $tmp 'private.index'
    Invoke-Git $PrivateRepo @('read-tree', $srcCommit) | Out-Null
    Remove-FromIndex $PrivateRepo $privateOnly

    # Clear the Unity Cloud link IDs; the public project isn't linked to anyone's Unity account.
    $entry = @(Invoke-Git $PrivateRepo @('ls-files', '-s', '--', $ProjectSettings))
    if ($entry.Count) {
        $mode, $sha = ($entry[0] -split '\s+')[0, 1]
        $file = Join-Path $tmp 'ProjectSettings.asset'
        Save-Blob $PrivateRepo $sha $file
        $text = [IO.File]::ReadAllText($file)
        $clean = [regex]::Replace($text, '(?m)^(\s*(?:cloudProjectId|organizationId):)[^\r\n]*', '$1 ')
        if ($clean -ne $text) {
            [IO.File]::WriteAllText($file, $clean, (New-Object Text.UTF8Encoding $false))
            $newSha = @(Invoke-Git $PrivateRepo @('hash-object', '-w', '--no-filters', $file))[0]
            Invoke-Git $PrivateRepo @('update-index', '--cacheinfo', "$mode,$newSha,$ProjectSettings") | Out-Null
        }
    }

    $exportTree = @(Invoke-Git $PrivateRepo @('write-tree'))[0]
    $exportCommit = @(Invoke-Git $PrivateRepo @('commit-tree', $exportTree, '-m', 'public export'))[0]
    Invoke-Git $PrivateRepo @('update-ref', 'refs/public-sync/export', $exportCommit) | Out-Null
    Remove-Item Env:GIT_INDEX_FILE

    # 2. Public clone ----------------------------------------------------------------------------------------------
    if (-not (Test-Path (Join-Path $PublicRepo '.git'))) {
        Write-Host "Cloning the public repo into $PublicRepo ..."
        & $Git clone -q -c core.longpaths=true $PublicUrl $PublicRepo
        if ($LASTEXITCODE -ne 0) { throw "Couldn't clone $PublicUrl." }
    } else {
        $url = @(Invoke-Git $PublicRepo @('remote', 'get-url', 'origin'))[0]
        if ($url -notmatch 'JessieRoeder/vr-physics-lab') { throw "$PublicRepo isn't a clone of the public repo (origin is $url)." }
        Invoke-Git $PublicRepo @('config', 'core.longpaths', 'true') | Out-Null
        Invoke-Git $PublicRepo @('fetch', '-q', 'origin') | Out-Null
    }
    $base = @(Invoke-Git $PublicRepo @('rev-parse', 'origin/main'))[0]
    Write-Host "Public:  origin/main ($($base.Substring(0, 7))) in $PublicRepo"

    # Only the export commit's own objects travel; it has no parent, so no private history comes along.
    Invoke-Git $PublicRepo @('fetch', '-q', $PrivateRepo, 'refs/public-sync/export:refs/public-sync/export') | Out-Null

    $env:GIT_INDEX_FILE = Join-Path $tmp 'public.index'
    Invoke-Git $PublicRepo @('read-tree', 'refs/public-sync/export') | Out-Null
    Remove-FromIndex $PublicRepo $publicOnly
    foreach ($p in $publicOnly) {
        foreach ($line in @(Invoke-Git $PublicRepo @('ls-tree', '-r', $base, '--', $p))) {
            $meta, $path = $line -split "`t", 2
            $m, $type, $s = $meta -split ' '
            Invoke-Git $PublicRepo @('update-index', '--add', '--cacheinfo', "$m,$s,$path") | Out-Null
        }
    }
    $finalTree = @(Invoke-Git $PublicRepo @('write-tree'))[0]
    Remove-Item Env:GIT_INDEX_FILE

    # 3. Scan for private details ----------------------------------------------------------------------------------
    $denyFile = Join-Path $tmp 'deny.txt'
    [IO.File]::WriteAllLines($denyFile, [string[]](Read-List 'deny-list.txt'), (New-Object Text.UTF8Encoding $false))
    $excludes = $UnityYaml | ForEach-Object { ":(exclude)$_" }
    $hits = @(Invoke-Git $PublicRepo (@('grep', '-n', '-I', '-E', '-f', $denyFile, $finalTree, '--', '.') + $excludes) -AllowFail)
    $hits += @(Invoke-Git $PublicRepo @('grep', '-n', '-E', '^\s*(cloudProjectId|organizationId): *[^ ]', $finalTree, '--', $ProjectSettings) -AllowFail)
    $hits += @(Invoke-Git $PublicRepo @('ls-tree', '-r', '--name-only', $finalTree) |
        Where-Object { $_ -match '(^|/)\.env$|ClaudeProxySettings\.asset$|\.apk$|(^|/)logs/.*\.jsonl$' } |
        ForEach-Object { "${_}: this file must never be published" })
    $hits = @($hits | Where-Object { $_ })
    if ($hits.Count) {
        Write-Host ''
        Write-Host "Stopped: $($hits.Count) line(s) look private. Nothing was published or changed." -ForegroundColor Red
        $hits | ForEach-Object { Write-Host ('  ' + ($_ -replace "^$finalTree`:", '')) }
        Write-Host ''
        Write-Host 'Reword those lines in the private repo (or move the detail to PRIVATE.md), commit, and run this again.'
        Write-Host 'If a match is a false alarm, narrow the pattern in tools/public-sync/deny-list.txt.'
        return 1
    }
    Write-Host 'Scan: no private details found.' -ForegroundColor Green

    # 4. Compare and make the branch -------------------------------------------------------------------------------
    $baseTree = @(Invoke-Git $PublicRepo @('rev-parse', "$base^{tree}"))[0]
    if ($finalTree -eq $baseTree) {
        Write-Host 'The public repo already matches. Nothing to publish.'
        return 0
    }
    Write-Host ''
    Write-Host 'Changes for the public repo:'
    Invoke-Git $PublicRepo @('diff', '--stat=120', $base, $finalTree) | ForEach-Object { Write-Host "  $_" }

    if ($DryRun) {
        Write-Host ''
        Write-Host 'Dry run: no branch made. Run again without -DryRun to make one.'
        return 0
    }
    $commit = @(Invoke-Git $PublicRepo @('commit-tree', $finalTree, '-p', $base, '-m', $Message))[0]
    $branch = 'sync-' + (Get-Date -Format 'yyyy-MM-dd-HHmm')
    Invoke-Git $PublicRepo @('branch', '--no-track', $branch, $commit) | Out-Null
    Write-Host ''
    Write-Host "Made branch $branch in the public repo." -ForegroundColor Green
    Write-Host 'Next, in GitHub Desktop:'
    Write-Host "  1. Open $PublicRepo (the first time: File > Add local repository)."
    Write-Host "  2. Switch to $branch, review the changes, then Publish branch and Create Pull Request."
    Write-Host '  3. Merge the pull request on GitHub.'
    return 0
}

$exitCode = 1
try {
    $exitCode = @(Invoke-Publish)[-1]
}
catch {
    Write-Host "Error: $_" -ForegroundColor Red
}
finally {
    Remove-Item Env:GIT_INDEX_FILE -ErrorAction SilentlyContinue
    Invoke-Git $PrivateRepo @('update-ref', '-d', 'refs/public-sync/export') -AllowFail | Out-Null
    if (Test-Path (Join-Path $PublicRepo '.git')) {
        Invoke-Git $PublicRepo @('update-ref', '-d', 'refs/public-sync/export') -AllowFail | Out-Null
    }
    Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
}
exit $exitCode
