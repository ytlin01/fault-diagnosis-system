# scripts/setup_neo4j.ps1
# Create an isolated Neo4j container and load every dumps/*.dump as a database with the same name.
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\setup_neo4j.ps1 [-Edition community] [-Fresh]
param(
  [ValidateSet('enterprise', 'community')]
  [string]$Edition = 'enterprise',
  # -Fresh: drop the container AND its data volume (dumps are reloaded); -Recreate: keep the volume
  [switch]$Fresh,
  [switch]$Recreate
)
# Native docker commands report expected conditions on stderr (e.g. "No such image"); with 'Stop'
# PowerShell 5.1 would turn those into terminating errors, so failures are checked explicitly instead.
$ErrorActionPreference = 'Continue'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$dumpDir = Join-Path $root 'dumps'

# Read ports and password from .env so nothing is hard-coded
$envMap = @{}
Get-Content (Join-Path $root '.env') | ForEach-Object {
  if ($_ -match '^\s*([A-Z0-9_]+)\s*=\s*(.*?)\s*$') { $envMap[$matches[1]] = $matches[2] }
}
$boltPort = [int]($envMap['NEO4J_URI'] -replace '.*:(\d+)$', '$1')
$httpPort = [int]($envMap['NEO4J_HTTP'] -replace '.*:(\d+)$', '$1')
$password = $envMap['NEO4J_PASSWORD']
$tag = "2026.04-$Edition"
$image = "neo4j:$tag"
# Docker Hub mirrors tried in order when the direct pull fails (network-dependent); the image is re-tagged afterwards
$mirrors = @('docker.m.daocloud.io', 'docker.1ms.run', 'dockerproxy.net')
$container = 'kgv1-demo-neo4j'
$volume = 'kgv1-demo-neo4j-data'
# Names used before the project was renamed; cleaned up so no stale container/volume lingers
$legacyContainer = 'kg-rag-neo4j'
$legacyVolume = 'kg-rag-neo4j-data'

function Test-Image([string]$ref) {
  docker image inspect $ref 2>$null | Out-Null
  return ($LASTEXITCODE -eq 0)
}

# --- Image -----------------------------------------------------------------
if (-not (Test-Image $image)) {
  $refs = @($image) + ($mirrors | ForEach-Object { "$_/library/neo4j:$tag" })
  $pulled = $false
  foreach ($ref in $refs) {
    foreach ($attempt in 1..2) {
      Write-Host "==> Pulling $ref (attempt $attempt)"
      docker pull $ref 2>&1 | Out-Host
      if ($LASTEXITCODE -eq 0) { $pulled = $true; break }
      Start-Sleep -Seconds 3
    }
    if ($pulled) {
      if ($ref -ne $image) { docker tag $ref $image | Out-Null }
      break
    }
  }
  if (-not $pulled) { throw "Could not pull $image directly or via mirrors ($($mirrors -join ', '))." }
} else {
  Write-Host "==> Image $image already present"
}

if ($Fresh -or $Recreate) {
  Write-Host '==> Removing existing container'
  docker rm -f $container 2>$null | Out-Null
  docker rm -f $legacyContainer 2>$null | Out-Null
}
if ($Fresh) {
  Write-Host '==> Removing existing data volume (dumps will be reloaded)'
  docker volume rm $volume 2>$null | Out-Null
  docker volume rm $legacyVolume 2>$null | Out-Null
}

# --- Container (created, not started yet) -----------------------------------
$exists = docker ps -a --filter "name=^${container}$" --format '{{.Names}}'
if (-not $exists) {
  Write-Host "==> Creating container (HTTP $httpPort / Bolt $boltPort)"
  $dockerArgs = @(
    'create', '--name', $container,
    '-p', "${httpPort}:7474", '-p', "${boltPort}:7687",
    '-e', "NEO4J_AUTH=neo4j/$password",
    '-e', 'NEO4J_server_memory_heap_initial__size=1G',
    '-e', 'NEO4J_server_memory_heap_max__size=2G',
    '-v', "${volume}:/data",
    '-v', "${dumpDir}:/dumps:ro"
  )
  if ($Edition -eq 'enterprise') { $dockerArgs += @('-e', 'NEO4J_ACCEPT_LICENSE_AGREEMENT=yes') }
  $dockerArgs += $image
  docker @dockerArgs | Out-Host
}

# --- Start the server (needed to register databases in the system catalog) ---
Write-Host '==> Starting Neo4j'
docker start $container | Out-Host

Write-Host '==> Waiting for Neo4j (up to 3 minutes)'
$deadline = (Get-Date).AddMinutes(3)
$ready = $false
do {
  Start-Sleep -Seconds 3
  $out = docker exec $container cypher-shell -u neo4j -p $password 'RETURN 1' 2>$null
  $ready = [bool]$out
} until ($ready -or (Get-Date) -gt $deadline)
if (-not $ready) {
  docker logs --tail 40 $container 2>&1 | Out-Host
  throw 'Neo4j container did not become ready within 3 minutes; see docker logs above'
}

# --- Register and load each dump --------------------------------------------
# Neo4j only knows databases listed in its system catalog, so a dump is made visible by:
# CREATE DATABASE (register) -> STOP -> neo4j-admin load --overwrite-destination -> START
$dumps = Get-ChildItem (Join-Path $dumpDir '*.dump') -ErrorAction SilentlyContinue
if (-not $dumps) { Write-Host '==> No .dump files found under dumps/ (nothing to load)' }
foreach ($dump in $dumps) {
  $db = $dump.BaseName
  Write-Host "==> Loading database '$db'"
  docker exec $container cypher-shell -u neo4j -p $password -d system "CREATE DATABASE ``$db`` IF NOT EXISTS" 2>&1 | Out-Host
  docker exec $container cypher-shell -u neo4j -p $password -d system "STOP DATABASE ``$db``" 2>&1 | Out-Host
  # Run as the neo4j user: the server runs as neo4j and cannot open root-owned store files
  docker exec --user neo4j $container neo4j-admin database load --from-path=/dumps --overwrite-destination $db 2>&1 |
    Where-Object { $_ -notmatch '^Files: \d+/\d+' } | Out-Host
  docker exec $container cypher-shell -u neo4j -p $password -d system "START DATABASE ``$db``" 2>&1 | Out-Host
}

Write-Host '==> Databases'
docker exec $container cypher-shell -u neo4j -p $password 'SHOW DATABASES YIELD name, currentStatus' 2>&1 | Out-Host
Write-Host ''
Write-Host "Done. Neo4j Browser: $($envMap['NEO4J_HTTP'])   login: neo4j / $password"
