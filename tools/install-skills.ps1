param(
    [Parameter(Mandatory = $true)]
    [string]$TargetDir,
    [switch]$PruneLegacy,
    [switch]$WhatIf
)

$ErrorActionPreference = 'Stop'

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$SkillsRoot = Join-Path $RepoRoot 'skills'
if (-not (Test-Path -LiteralPath $SkillsRoot)) {
    throw "Skills directory not found: $SkillsRoot"
}

$LegacyNames = @(
    'vrchat-avatar-editing',
    'vrchat-color-matching',
    'vrchat-face-sculpting',
    'vrchat-menu-localization',
    'vrchat-texture-opt',
    'ai-image-generation',
    'vrc-avatar-editing',
    'vrc-color-matching',
    'vrc-face-sculpting',
    'vrc-menu-localization'
)

if (-not (Test-Path -LiteralPath $TargetDir)) {
    if ($WhatIf) {
        Write-Output "[WhatIf] Would create directory: $TargetDir"
    } else {
        New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
    }
}

if ($PruneLegacy -and (Test-Path -LiteralPath $TargetDir)) {
    foreach ($oldName in $LegacyNames) {
        $oldPath = Join-Path $TargetDir $oldName
        if (Test-Path -LiteralPath $oldPath) {
            $item = Get-Item -LiteralPath $oldPath -Force
            if ($WhatIf) {
                Write-Output "[WhatIf] Would remove legacy skill: $oldPath (LinkType=$($item.LinkType))"
            } elseif ($item.LinkType) {
                cmd /c rmdir "$oldPath" | Out-Null
                Write-Output "Removed legacy link: $oldPath"
            } else {
                Remove-Item -LiteralPath $oldPath -Recurse -Force
                Write-Output "Removed legacy copy: $oldPath"
            }
        }
    }
}

$skillDirs = Get-ChildItem -LiteralPath $SkillsRoot -Directory | Where-Object { $_.Name -like 'vrc-*' } | Sort-Object Name
foreach ($dir in $skillDirs) {
    $linkPath = Join-Path $TargetDir $dir.Name
    $targetPath = $dir.FullName

    if (Test-Path -LiteralPath $linkPath) {
        $existing = Get-Item -LiteralPath $linkPath -Force
        $currentTarget = if ($existing.Target) { ($existing.Target | Select-Object -First 1) } else { '' }
        if ($existing.LinkType -eq 'Junction' -and ($currentTarget -ieq $targetPath)) {
            Write-Output "OK (unchanged): $linkPath -> $targetPath"
            continue
        }
        if ($WhatIf) {
            Write-Output "[WhatIf] Would replace $linkPath -> $targetPath"
            continue
        }
        if ($existing.LinkType) {
            cmd /c rmdir "$linkPath" | Out-Null
        } else {
            Remove-Item -LiteralPath $linkPath -Recurse -Force
        }
    }

    if ($WhatIf) {
        Write-Output "[WhatIf] Would create Junction: $linkPath -> $targetPath"
    } else {
        cmd /c mklink /J "$linkPath" "$targetPath" | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "mklink failed for $linkPath -> $targetPath"
        }
        Write-Output "Linked: $linkPath -> $targetPath"
    }
}

Write-Output "Done: $($skillDirs.Count) vrc-* skills synced to $TargetDir"
