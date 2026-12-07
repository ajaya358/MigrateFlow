#Requires -Version 7.2
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateSet('Initialize', 'CopyHash', 'CopyPassword')]
    [string]$Action
)

$ErrorActionPreference = 'Stop'
if (-not $IsWindows) { throw 'This helper requires Windows current-user data protection.' }
$directory = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'MigrateFlow'
$file = Join-Path $directory 'reviewer.dpapi'

if ($Action -eq 'Initialize') {
    if (Test-Path -LiteralPath $file) { throw 'A reviewer credential already exists.' }
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
    $alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789'
    $groups = foreach ($group in 1..4) {
        -join $(foreach ($position in 1..5) {
            $alphabet[[Security.Cryptography.RandomNumberGenerator]::GetInt32($alphabet.Length)]
        })
    }
    $protected = ConvertTo-SecureString ($groups -join '-') -AsPlainText -Force
    $stream = [IO.File]::Open($file, [IO.FileMode]::CreateNew)
    try {
        $encoded = [Text.Encoding]::UTF8.GetBytes((ConvertFrom-SecureString $protected))
        $stream.Write($encoded)
    }
    finally {
        $stream.Dispose()
        $protected.Dispose()
    }
    Write-Output 'Reviewer password generated and encrypted for this Windows user.'
    return
}

$protected = ConvertTo-SecureString ([IO.File]::ReadAllText($file))
$password = [System.Net.NetworkCredential]::new('', $protected).Password
try {
    if ($Action -eq 'CopyPassword') {
        Set-Clipboard -Value $password
    }
    else {
        $salt = [Security.Cryptography.RandomNumberGenerator]::GetBytes(16)
        $digest = [Security.Cryptography.Rfc2898DeriveBytes]::Pbkdf2(
            $password, $salt, 600000, [Security.Cryptography.HashAlgorithmName]::SHA256, 32
        )
        $saltHex = [Convert]::ToHexString($salt).ToLowerInvariant()
        $digestHex = [Convert]::ToHexString($digest).ToLowerInvariant()
        Set-Clipboard -Value ('pbkdf2_sha256${0}${1}' -f $saltHex, $digestHex)
    }
    Write-Output 'Copied to the clipboard. Clear it after pasting.'
}
finally {
    $protected.Dispose()
    Remove-Variable password -ErrorAction SilentlyContinue
}
