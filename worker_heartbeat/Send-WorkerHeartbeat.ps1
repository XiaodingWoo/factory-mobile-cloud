param(
    [Parameter(Mandatory)][ValidatePattern('^[a-z0-9]{20}$')][string]$Project,
    [Parameter(Mandatory)][guid]$DatabaseId,
    [Parameter(Mandatory)][string]$StatusPath,
    [Parameter(Mandatory)][string]$CredentialPath,
    [Parameter(Mandatory)][string]$PublicApiKeyPath,
    [switch]$Once
)

$ErrorActionPreference = 'Stop'

function Send-WorkerHeartbeat {
    $worker = Get-Content -Raw -LiteralPath $StatusPath -Encoding UTF8 | ConvertFrom-Json
    if ($worker.database_id -ne $DatabaseId.ToString()) { throw 'Wrong Worker installation' }
    if ($worker.state -notin @('cycle_finished', 'retrying')) { throw 'Unexpected Worker state' }
    if ($worker.updated_at -is [datetime]) {
        $observed = [datetimeoffset]$worker.updated_at
    }
    else {
        $observed = [datetimeoffset]::Parse([string]$worker.updated_at, [cultureinfo]::InvariantCulture)
    }
    $age = ([datetimeoffset]::UtcNow - $observed).TotalSeconds
    if ($age -lt -30 -or $age -gt 120) { return $false }

    $apiKey = (Get-Content -LiteralPath $PublicApiKeyPath -Raw).Trim()
    # The observer accepts only a public API key and the dedicated telemetry credential.
    if ($apiKey -cnotmatch '^sb_publishable_[A-Za-z0-9_-]+$') { throw 'Publishable key required' }
    $secure = (Get-Content -LiteralPath $CredentialPath -Raw).Trim() | ConvertTo-SecureString
    $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($buffer)
        if ($token -cnotmatch '^[0-9a-f]{64}$') { throw 'Telemetry credential is invalid' }
        $request = @{
            Method = 'Post'
            Uri = "https://$Project.supabase.co/rest/v1/rpc/mobile_report_worker_heartbeat_v1"
            Headers = @{apikey = $apiKey}
            ContentType = 'application/json'
            Body = (@{
                p_token = $token
                p_worker_at = $observed.ToUniversalTime().ToString('o')
                p_worker_state = $worker.state
            } | ConvertTo-Json -Compress)
            TimeoutSec = 10
            MaximumRedirection = 0
        }
        $result = Invoke-RestMethod @request
        if ($result -isnot [bool]) { throw 'Unexpected heartbeat acknowledgement' }
        return $result
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($buffer)
        $secure.Dispose()
    }
}

# Tests dot-source the sender without starting the observer.
if ($MyInvocation.InvocationName -ne '.') {
    do {
        try {
            $null = Send-WorkerHeartbeat
        }
        catch {
            Write-Warning 'Worker heartbeat was not delivered. The observer will retry.'
            if ($Once) { exit 1 }
        }
        if (-not $Once) { Start-Sleep -Seconds 30 }
    } while (-not $Once)
}
