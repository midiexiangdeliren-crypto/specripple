param(
    [Parameter(Mandatory)]
    [string]$BinDirectory,
    [ValidateSet('shared', 'A', 'B')]
    [string[]]$Arms = @('shared', 'A', 'B')
)

$ErrorActionPreference = 'Stop'
$bin = (Resolve-Path -LiteralPath $BinDirectory).Path
$sandbox = Join-Path ([IO.Path]::GetTempPath()) ('durable-news-pg-' + [guid]::NewGuid().ToString('N'))
$data = Join-Path $sandbox 'data'
$result = Join-Path $PSScriptRoot 'results/reviewer'
$oracle = Join-Path $PSScriptRoot 'reviewer/test_durable_news.py'
$null = New-Item -ItemType Directory -Path $sandbox,$result -Force
& "$bin/initdb.exe" -D $data -U experiment_user -A trust --no-locale --encoding=UTF8 | Select-Object -Last 4
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$socket = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
$socket.Start()
$port = $socket.LocalEndpoint.Port
$socket.Stop()
& "$bin/pg_ctl.exe" -D $data -l (Join-Path $sandbox 'postgres.log') -o "-h 127.0.0.1 -p $port" -w start
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$env:PYTHONIOENCODING = 'utf-8'
try {
    foreach ($arm in $Arms) {
        $tree = Join-Path $env:USERPROFILE "WorkBuddy/AIplatform-durable-news/$arm"
        $db = 'delivery_' + $arm.ToLowerInvariant()
        @'
import asyncio, sys
import asyncpg

async def main():
    port, name = sys.argv[1:]
    assert name in {"delivery_shared", "delivery_a", "delivery_b"}
    connection = await asyncpg.connect(host="127.0.0.1", port=int(port), user="experiment_user", database="postgres")
    try:
        await connection.execute(f"CREATE DATABASE {name}")
    finally:
        await connection.close()

asyncio.run(main())
'@ | & "$tree/backend/.venv/Scripts/python.exe" - $port $db
        if ($LASTEXITCODE -ne 0) { throw "Cannot create database for $arm" }
        $env:RESEARCH_NEWS_PG_URL = "postgresql+asyncpg://experiment_user@127.0.0.1:$port/$db"
        $xml = Join-Path $result "$arm.xml"
        Push-Location -LiteralPath $tree
        try {
            uv run --project backend --locked --offline python -m pytest -q --tb=short -c backend/pyproject.toml $oracle "--junitxml=$xml" | Tee-Object -LiteralPath (Join-Path $result "$arm.txt")
            Write-Output "PostgreSQL $arm exit=$LASTEXITCODE"
            if ($arm -ne 'shared') {
                $supplement = Join-Path $PSScriptRoot 'reviewer/test_worker_scenarios.py'
                uv run --project backend --locked --offline python -m pytest -q --tb=short -c backend/pyproject.toml $supplement | Tee-Object -LiteralPath (Join-Path $result "$arm-worker.txt")
                Write-Output "PostgreSQL $arm worker scenarios exit=$LASTEXITCODE"
            }
        } finally {
            Pop-Location
        }
    }
} finally {
    Remove-Item Env:RESEARCH_NEWS_PG_URL -ErrorAction SilentlyContinue
    & "$bin/pg_ctl.exe" -D $data -m fast -w stop
}
