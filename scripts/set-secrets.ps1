# Stores the Discord secrets in AWS Secrets Manager. Run it yourself; input is hidden.
param(
    [string]$SecretName = "join-watch/app",
    [string]$Region = "us-east-1"
)
$ErrorActionPreference = "Stop"

function Read-Hidden($prompt) {
    $secure = Read-Host $prompt -AsSecureString
    return (New-Object System.Net.NetworkCredential("", $secure)).Password.Trim()
}

$botToken = Read-Hidden "Discord bot token"
$clientSecret = Read-Hidden "Discord OAuth2 client secret"
if (-not $botToken -or -not $clientSecret) { throw "Both values are required." }

$bytes = New-Object byte[] 48
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)

$json = @{
    DISCORD_BOT_TOKEN     = $botToken
    DISCORD_CLIENT_SECRET = $clientSecret
    SESSION_SECRET        = [Convert]::ToBase64String($bytes)
} | ConvertTo-Json -Compress

# A temporary file keeps the secrets off the command line
$file = [System.IO.Path]::GetTempFileName()
try {
    [System.IO.File]::WriteAllText($file, $json, (New-Object System.Text.UTF8Encoding($false)))
    aws secretsmanager put-secret-value --secret-id $SecretName --region $Region --secret-string "file://$file" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "aws secretsmanager put-secret-value failed." }
    Write-Host "Secret '$SecretName' updated."
}
finally {
    Remove-Item $file -Force -Confirm:$false
}
