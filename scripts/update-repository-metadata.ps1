param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$owner = 'saileshchikkam'
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw 'Install GitHub CLI (gh) first.' }
$login = gh api user --jq .login
if ($LASTEXITCODE -ne 0 -or $login -ne $owner) { throw "Authenticate gh as $owner before proceeding." }
$items = Get-Content -Raw (Join-Path $PSScriptRoot '../docs/repository-metadata.json') | ConvertFrom-Json
$failures = @()
foreach ($item in $items) {
    $repo = "$owner/$($item.name)"
    $current = gh repo view $repo --json nameWithOwner,visibility,description,homepageUrl,repositoryTopics | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $null -eq $current -or $current.visibility -ne 'PUBLIC' -or $current.nameWithOwner -cne $repo) {
        $failures += $repo
        Write-Warning "Skipped: could not verify public repository $repo"
        continue
    }
    $argsList = @('repo','edit',$repo,'--description',[string]$item.description)
    if ($item.homepage) { $argsList += @('--homepage',[string]$item.homepage) }
    $existing = @($current.repositoryTopics | ForEach-Object { $_.name })
    $missing = @($item.topics | Where-Object { $_ -notin $existing } | Select-Object -First ([Math]::Max(0,20-$existing.Count)))
    if ($missing.Count -gt 0) { $argsList += @('--add-topic',($missing -join ',')) }
    Write-Host "$repo : $($item.description)"
    Write-Host "  Website: $($item.homepage) (blank means preserve existing)"
    Write-Host "  Add topics: $($missing -join ', ')"
    if ($Apply) {
        & gh @argsList
        if ($LASTEXITCODE -ne 0) { $failures += $repo; continue }
        $after = gh repo view $repo --json description,homepageUrl,repositoryTopics | ConvertFrom-Json
        $afterTopics = @($after.repositoryTopics | ForEach-Object { $_.name })
        if ($LASTEXITCODE -ne 0 -or $after.description -ne $item.description -or ($item.homepage -and $after.homepageUrl.TrimEnd('/') -ne $item.homepage.TrimEnd('/')) -or @($missing | Where-Object { $_ -notin $afterTopics }).Count -gt 0) { $failures += $repo; Write-Warning "Verification failed: $repo" }
    }
}
if ($failures.Count -gt 0) { throw "Incomplete repositories: $($failures -join ', ')" }
if ($Apply) { Write-Host 'All manifest entries processed and checked.' } else { Write-Host 'Dry run only. Review output and rerun with -Apply to edit metadata.' }
