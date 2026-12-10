# push.ps1 — publish mcjig to GitHub, with the prerequisites checked first.
#
#   .\push.ps1
#
# Why this exists: the failure mode here is not git, it is pasting a README's
# example output into a shell and getting a wall of red. This only runs real
# commands, and it tells you exactly which step is blocked.

$ErrorActionPreference = 'Stop'
$owner = 'emperor88mc'
$repo  = 'mcjig'

Write-Host "`n=== 1. checks ===" -ForegroundColor Cyan

if (-not (Test-Path '.git')) {
    throw "Not a git repository. cd into the mcjig folder first."
}
if (-not (Test-Path 'src\mcjig\__init__.py')) {
    throw "This does not look like the mcjig repo (src\mcjig missing)."
}
Write-Host "  [ok]   in the mcjig repository"

$status = git status --porcelain
if ($status) {
    Write-Host "  [warn] uncommitted changes:" -ForegroundColor Yellow
    $status | ForEach-Object { Write-Host "         $_" }
} else {
    Write-Host "  [ok]   working tree clean"
}

$tags = git tag -l
if ($tags) { Write-Host "  [ok]   tags: $($tags -join ', ')" }
else { Write-Host "  [warn] no tags - releases will have no version" -ForegroundColor Yellow }

# The repo must exist on GitHub before a push can work. This is the step that
# was missing, and its failure ("Repository not found") looks like an auth error.
Write-Host "`n=== 2. does $owner/$repo exist on GitHub? ===" -ForegroundColor Cyan
$exists = $false
try {
    Invoke-WebRequest -Uri "https://api.github.com/repos/$owner/$repo" `
        -UseBasicParsing -TimeoutSec 20 -Headers @{ 'User-Agent' = 'push-ps1' } | Out-Null
    $exists = $true
    Write-Host "  [ok]   repository exists"
} catch {
    if ($_.Exception.Response.StatusCode.value__ -eq 404) {
        Write-Host "  [BLOCKED] not created yet" -ForegroundColor Yellow
        Write-Host ""
        Write-Host "  Open this link and create the repo:" -ForegroundColor White
        Write-Host "    https://github.com/new" -ForegroundColor Green
        Write-Host ""
        Write-Host "  Repository name : $repo"
        Write-Host "  Visibility      : Public"
        Write-Host "  Do NOT tick 'Add a README', '.gitignore', or 'license'." -ForegroundColor Yellow
        Write-Host "  Those create a commit that conflicts with your local history."
        Write-Host ""
        Write-Host "  Then run this script again."
        exit 1
    }
    throw
}

Write-Host "`n=== 3. remote ===" -ForegroundColor Cyan
$url = "https://github.com/$owner/$repo.git"
$current = git remote get-url origin 2>$null
if ($current) {
    if ($current -ne $url) {
        Write-Host "  [fix]  origin was $current, setting to $url"
        git remote set-url origin $url
    } else {
        Write-Host "  [ok]   origin -> $url"
    }
} else {
    git remote add origin $url
    Write-Host "  [ok]   origin added -> $url"
}

Write-Host "`n=== 4. push ===" -ForegroundColor Cyan
Write-Host "  A browser window may open for GitHub sign-in."
Write-Host "  That is Git Credential Manager, not this script."
git push -u origin main --tags
if ($LASTEXITCODE -ne 0) {
    Write-Host "`n  Push failed." -ForegroundColor Red
    Write-Host "  If it says 'Repository not found', the repo does not exist yet (step 2)."
    Write-Host "  If it says 'authentication failed', run:  git credential-manager configure"
    exit 1
}

Write-Host "`n=== done ===" -ForegroundColor Green
Write-Host "  repo    : https://github.com/$owner/$repo"
Write-Host "  release : https://github.com/$owner/$repo/releases/tag/v0.1.0"
Write-Host ""
Write-Host "  Next, file the 12 seeded issues (needs the gh CLI):"
Write-Host "    python scripts\file_issues.py --dry-run"
Write-Host "    python scripts\file_issues.py"
