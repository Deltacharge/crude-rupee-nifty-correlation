param(
    [Parameter(Mandatory)]
    [ValidatePattern('^\d{4}-\d{2}-\d{2}$')]
    [string]$RetrievalDate
)

$ErrorActionPreference = 'Stop'
$raw = Join-Path (Split-Path -Parent $PSScriptRoot) 'data/raw'
New-Item -ItemType Directory -Path $raw -Force | Out-Null

$eiaUrl = 'https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls'
$fxUrl = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXINUS&cosd=2016-03-01'
$nseUrl = 'https://www.niftyindices.com/BackPage/getHistoricaldatatabletoString'
$end = [datetime]::ParseExact($RetrievalDate, 'yyyy-MM-dd', [cultureinfo]::InvariantCulture)
$endText = $end.ToString('dd-MMM-yyyy', [cultureinfo]::InvariantCulture)

$eiaPath = Join-Path $raw "RBRTEd_$RetrievalDate.xls"
if (-not (Test-Path -LiteralPath $eiaPath)) {
    Invoke-WebRequest -Uri $eiaUrl -TimeoutSec 60 -OutFile $eiaPath
}

foreach ($index in 'NIFTY 50', 'NIFTY 500') {
    $file = Join-Path $raw "$($index.Replace(' ', '_'))_$RetrievalDate.json"
    if (Test-Path -LiteralPath $file) { continue }
    $body = @{ cinfo = "{'name':'$index','startDate':'01-Apr-2016','endDate':'$endText','indexName':'$index'}" } |
        ConvertTo-Json -Compress
    $response = Invoke-WebRequest -Uri $nseUrl -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 60
    $rows = ConvertFrom-Json -InputObject $response.Content
    if (-not $rows -or $rows[0].INDEX_NAME -ne $index) {
        throw "NSE returned no recognizable history for $index. Export from the official Historical Data page."
    }
    Set-Content -LiteralPath $file -Value $response.Content -Encoding utf8
}

$fxPath = Join-Path $raw "DEXINUS_$RetrievalDate.csv"
if (-not (Test-Path -LiteralPath $fxPath)) {
    try {
        $response = Invoke-WebRequest -Uri $fxUrl -TimeoutSec 45
        if ($response.Content -notmatch '^observation_date,DEXINUS') {
            throw 'FRED did not return the expected CSV.'
        }
        Set-Content -LiteralPath $fxPath -Value $response.Content -Encoding utf8
    } catch {
        throw "Open https://fred.stlouisfed.org/series/DEXINUS, set the start date to 2016-03-01, and save Download > CSV (data) as $fxPath. $($_.Exception.Message)"
    }
}
