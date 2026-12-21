# scripts/start_demo.ps1
# Make sure the Neo4j container and embedding model are ready, then launch the Streamlit demo.
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\start_demo.ps1 [-Port 8501] [-NoBrowser]
param([int]$Port = 8501, [switch]$NoBrowser, [switch]$CheckOnly)
# Native docker commands report expected conditions on stderr; check exit codes explicitly instead of 'Stop'
$ErrorActionPreference = 'Continue'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root

# 1. Docker must be running (Docker Desktop -> "Engine running")
docker info 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
  Write-Host 'Docker is not running. Start Docker Desktop, wait for "Engine running", then re-run this script.' -ForegroundColor Yellow
  exit 1
}

# 2. Neo4j container: start it if it exists, run the full setup (pull + load dumps) otherwise
$running = docker ps --filter 'name=^kgv1-demo-neo4j$' --format '{{.Names}}'
if (-not $running) {
  $exists = docker ps -a --filter 'name=^kgv1-demo-neo4j$' --format '{{.Names}}'
  if ($exists) {
    Write-Host '==> Starting existing Neo4j container'
    docker start kgv1-demo-neo4j | Out-Null
  } else {
    & (Join-Path $PSScriptRoot 'setup_neo4j.ps1')
  }
}

# 3. Embedding model
$models = ollama list 2>$null | Out-String
if ($LASTEXITCODE -ne 0) { throw 'Start Ollama and retry.' }
if ($models -notmatch 'bge-m3') {
  Write-Host '==> Pulling bge-m3 embedding model'
  ollama pull bge-m3 | Out-Host
}

# 4. Check the same settings and Bolt connection used by Streamlit.
$env:UV_CACHE_DIR = Join-Path $root '.uv-cache'
$env:UV_INDEX_URL = 'https://pypi.tuna.tsinghua.edu.cn/simple'
$env:PYTHONUTF8 = '1'
uv run python scripts/check_ready.py
if ($LASTEXITCODE -ne 0) { throw 'Demo startup checks failed. See the message above.' }
if ($CheckOnly) { return }

# 5. Launch the UI. Headless mode skips Streamlit's first-run email prompt and its own browser
#    auto-open (os.startfile fails with "Access is denied" for some default-browser setups); the
#    browser is opened from PowerShell instead, and the URL is printed in case that fails too.
$url = "http://localhost:$Port"
Write-Host ""
Write-Host "Demo UI : $url"
Write-Host "Neo4j   : see .env (NEO4J_HTTP)"
Write-Host "Press Ctrl+C to stop."
Write-Host ""
if (-not $NoBrowser) {
  Start-Job -ScriptBlock { param($target) Start-Sleep -Seconds 5; try { Start-Process $target } catch { } } -ArgumentList $url | Out-Null
}
uv run streamlit run app.py --server.address localhost --server.port $Port --server.headless true --browser.gatherUsageStats false
