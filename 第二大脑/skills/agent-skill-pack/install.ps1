# install.ps1 - reinstall the external agent skills into ~/.claude/skills
# ASCII only on purpose: PowerShell 5.1 reads BOM-less files as ANSI (GBK), so non-ASCII would break.
# Usage: powershell -ExecutionPolicy Bypass -File install.ps1
# Safe to re-run: it overwrites the skill folders it owns and leaves everything else alone.

$ErrorActionPreference = "Stop"

$SkillsDir = Join-Path $HOME ".claude\skills"
$Tmp = Join-Path $env:TEMP ("agent-skill-pack-" + [guid]::NewGuid().ToString("N").Substring(0, 8))

New-Item -ItemType Directory -Force $SkillsDir | Out-Null
New-Item -ItemType Directory -Force $Tmp | Out-Null

function Clone-Repo {
    param([string]$Url, [string]$Name)
    $dst = Join-Path $Tmp $Name
    Write-Host "[clone] $Url" -ForegroundColor Cyan
    git clone --depth 1 --quiet $Url $dst
    if ($LASTEXITCODE -ne 0) { throw "git clone failed: $Url" }
    return $dst
}

function Copy-Skill {
    param([string]$From, [string]$To)
    $target = Join-Path $SkillsDir $To
    if (Test-Path $target) { Remove-Item -Recurse -Force $target }
    Copy-Item -Recurse -Force $From $target
    Write-Host "[skill] $To" -ForegroundColor Green
}

try {
    # ---- repo clone ----
    $vskills = Clone-Repo "https://github.com/vercel-labs/skills.git" "vercel-skills"
    $anthropic = Clone-Repo "https://github.com/anthropics/skills.git" "anthropic-skills"
    $pskoett = Clone-Repo "https://github.com/pskoett/pskoett-ai-skills.git" "pskoett"
    $matt = Clone-Repo "https://github.com/mattpocock/skills.git" "mattpocock"
    $human = Clone-Repo "https://github.com/op7418/Humanizer-zh.git" "humanizer-zh"
    $taste = Clone-Repo "https://github.com/Leonxlnx/taste-skill.git" "taste-skill"
    $abrowser = Clone-Repo "https://github.com/vercel-labs/agent-browser.git" "agent-browser"

    # ---- file-based skills ----
    Copy-Skill (Join-Path $vskills "skills\find-skills") "find-skills"
    Copy-Skill (Join-Path $anthropic "skills\skill-creator") "skill-creator"
    Copy-Skill (Join-Path $pskoett ".agents\skills\self-improvement") "self-improvement"
    Copy-Skill (Join-Path $matt "skills\productivity\grill-me") "grill-me"
    Copy-Skill (Join-Path $matt "skills\productivity\grilling") "grilling"
    Copy-Skill $human "humanizer-zh"
    Copy-Skill (Join-Path $taste "skills\taste-skill") "design-taste-frontend"

    # agent-browser: only the stub SKILL.md; the real guide is served by the CLI.
    $abTarget = Join-Path $SkillsDir "agent-browser"
    if (Test-Path $abTarget) { Remove-Item -Recurse -Force $abTarget }
    New-Item -ItemType Directory -Force $abTarget | Out-Null
    Copy-Item (Join-Path $abrowser "skills\agent-browser\SKILL.md") $abTarget
    Write-Host "[skill] agent-browser (stub)" -ForegroundColor Green

    # ---- CLI tools ----
    Write-Host "[npm] installing agent-browser" -ForegroundColor Cyan
    npm i -g agent-browser
    if ($LASTEXITCODE -ne 0) { Write-Warning "npm install failed; run: npm i -g agent-browser" }

    Write-Host "[cli] downloading Chrome for agent-browser (~205MB)" -ForegroundColor Cyan
    agent-browser install
    if ($LASTEXITCODE -ne 0) { Write-Warning "agent-browser install failed; run it manually" }

    Write-Host "[uv] installing agent-reach" -ForegroundColor Cyan
    uv tool install --force https://github.com/Panniantong/Agent-Reach/releases/latest/download/agent-reach.zip
    if ($LASTEXITCODE -ne 0) { Write-Warning "uv install failed; see docs/install.md in Agent-Reach" }

    # setup also writes ~/.claude/skills/agent-reach (overwrites the copy above, on purpose).
    agent-reach setup
    Write-Host "[note] agent-reach setup prints JSON; check ok, and per-channel errors under default_channels" -ForegroundColor Yellow

    # ---- verify ----
    Write-Host ""
    Write-Host "=== verify ===" -ForegroundColor Cyan
    Write-Host ("skills dir: " + $SkillsDir)
    Get-ChildItem $SkillsDir -Directory | Select-Object -ExpandProperty Name | ForEach-Object { Write-Host ("  - " + $_) }
    Write-Host ("agent-browser: " + (agent-browser --version))
    Write-Host ("agent-reach:    " + (agent-reach version))
}
finally {
    Remove-Item -Recurse -Force $Tmp -ErrorAction SilentlyContinue
}
