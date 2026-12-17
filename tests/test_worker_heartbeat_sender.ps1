$ErrorActionPreference = 'Stop'
$temp = Join-Path ([IO.Path]::GetTempPath()) ('fmis-heartbeat-test-' + [guid]::NewGuid().ToString('N'))
$null = New-Item -Path $temp -ItemType Directory
$fixture = Join-Path $temp 'worker_status.json'
$credential = Join-Path $temp 'heartbeat.dpapi'
$publishable = Join-Path $temp 'publishable.txt'
$testId = [guid]::NewGuid()
$script:reports = @()
function Invoke-RestMethod {
    param($Method,$Uri,$Headers,$ContentType,$Body,$TimeoutSec,$MaximumRedirection)
    if ($Method -ne 'Post' -or $Uri -ne 'https://abcdefghijklmnopqrst.supabase.co/rest/v1/rpc/mobile_report_worker_heartbeat_v1' -or $MaximumRedirection -ne 0) {
        throw 'Unexpected transport route'
    }
    if ($Headers.apikey -ne 'sb_publishable_synthetic' -or $Headers.ContainsKey('Authorization')) { throw 'Unexpected credentials' }
    $script:reports += ($Body | ConvertFrom-Json)
    return $true
}
function Set-Fixture($workerState, $secondsOld, $id) {
    @{database_id=$id.ToString();state=$workerState;updated_at=[datetimeoffset]::UtcNow.AddSeconds(-$secondsOld).ToString('o');error_type='PrivateExample'} |
        ConvertTo-Json -Compress | Set-Content -LiteralPath $fixture
}
try {
    ('a' * 64 | ConvertTo-SecureString -AsPlainText -Force) | ConvertFrom-SecureString | Set-Content -LiteralPath $credential
    'sb_publishable_synthetic' | Set-Content -LiteralPath $publishable
    . (Join-Path $PWD 'worker_heartbeat/Send-WorkerHeartbeat.ps1') -Project abcdefghijklmnopqrst -DatabaseId $testId -StatusPath $fixture -CredentialPath $credential -PublicApiKeyPath $publishable
    Set-Fixture 'cycle_finished' 0 $testId
    if (-not (Send-WorkerHeartbeat)) { throw 'Normal report missing' }
    Set-Fixture 'retrying' 0 $testId
    if (-not (Send-WorkerHeartbeat)) { throw 'Error report missing' }
    Set-Fixture 'cycle_finished' 121 $testId
    if (Send-WorkerHeartbeat) { throw 'Stale fixture was reported' }
    Set-Fixture 'cycle_finished' 0 ([guid]::NewGuid())
    $wrongIdRejected = $false
    try { $null = Send-WorkerHeartbeat } catch { $wrongIdRejected = $_.Exception.Message -eq 'Wrong Worker installation' }
    if (-not $wrongIdRejected) { throw 'Unrelated Worker not rejected' }
    Set-Fixture 'cycle_finished' 0 $testId
    'sb_secret_synthetic' | Set-Content -LiteralPath $publishable
    $broadKeyRejected = $false
    try { $null = Send-WorkerHeartbeat } catch { $broadKeyRejected = $_.Exception.Message -eq 'Publishable key required' }
    if (-not $broadKeyRejected) { throw 'Broad key not rejected' }
    if ($script:reports.Count -ne 2 -or $script:reports[0].p_worker_state -ne 'cycle_finished' -or $script:reports[1].p_worker_state -ne 'retrying') {
        throw 'Unexpected heartbeat payloads'
    }
    if (($script:reports[1].PSObject.Properties.Name | Sort-Object) -join ',' -ne 'p_token,p_worker_at,p_worker_state') { throw 'Unexpected payload fields' }
    'PASS isolated PowerShell sender, DPAPI readback, report shape, stale/Wrong Worker/service-key rejection'
}
finally {
    foreach ($file in @($fixture,$credential,$publishable)) { if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file } }
    Remove-Item -LiteralPath $temp
}
