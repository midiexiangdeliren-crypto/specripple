param(
    [Parameter(Mandatory)]
    [string]$BinDirectory,
    [ValidateSet('shared', 'A', 'B', 'natural')]
    [string[]]$Arms = @('shared', 'A', 'B', 'natural')
)

$ErrorActionPreference = 'Stop'
$bin = (Resolve-Path -LiteralPath $BinDirectory).Path
$cluster = Join-Path ([IO.Path]::GetTempPath()) ('aiplatform-news-pg-' + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $cluster
$data = Join-Path $cluster 'data'
$log = Join-Path $cluster 'postgres.log'
$oracle = Join-Path $PSScriptRoot 'reviewer/test_news_postgres.py'
$results = Join-Path $PSScriptRoot 'results/postgres'
$null = New-Item -ItemType Directory -Path $results -Force

& "$bin/initdb.exe" -D $data -U experiment_user -A trust --no-locale --encoding=UTF8 | Select-Object -Last 4
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
$listener.Start()
$port = $listener.LocalEndpoint.Port
$listener.Stop()
& "$bin/pg_ctl.exe" -D $data -l $log -o "-h 127.0.0.1 -p $port" -w start
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$env:RESEARCH_NEWS_PG_URL = "postgresql+asyncpg://experiment_user@127.0.0.1:$port/postgres"
$env:PYTHONIOENCODING = 'utf-8'
try {
    foreach ($arm in $Arms) {
        $tree = Join-Path $env:USERPROFILE "WorkBuddy/AIplatform-news-architecture/$arm"
        Push-Location -LiteralPath $tree
        try {
            $file = Join-Path $results "$arm.txt"
            uv run --project backend --locked --offline python -m pytest -q --tb=line -c backend/pyproject.toml $oracle | Tee-Object -LiteralPath $file
            Write-Output "PostgreSQL verification $arm exit=$LASTEXITCODE"
        } finally {
            Pop-Location
        }
    }
} finally {
    Remove-Item Env:RESEARCH_NEWS_PG_URL
    & "$bin/pg_ctl.exe" -D $data -m fast -w stop
}
