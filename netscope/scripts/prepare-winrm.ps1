<#
.SYNOPSIS
  Prepares a Windows host for NetScope management over WinRM/HTTPS.
.DESCRIPTION
  Creates a self-signed certificate, registers an HTTPS listener on 5986,
  opens the firewall and enables LocalAccountTokenFilterPolicy so that
  local administrator accounts receive a full admin token remotely.
  Run as Administrator.
.PARAMETER AllowedIp
  Optional. Restricts the firewall rule to the NetScope server IP.
#>
[CmdletBinding()]
param(
    [string]$AllowedIp = "",
    [int]$CertValidYears = 5
)

$ErrorActionPreference = 'Stop'

function Write-Step($m) { Write-Host "`n==> $m" -ForegroundColor Cyan }
function Write-Ok($m)   { Write-Host "    OK  $m" -ForegroundColor Green }
function Write-Warn($m) { Write-Host "    !!  $m" -ForegroundColor Yellow }

if (-not ([Security.Principal.WindowsPrincipal] `
      [Security.Principal.WindowsIdentity]::GetCurrent()
      ).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "This script must run elevated (Run as Administrator)."
}

Write-Step "Enabling PowerShell remoting"
Enable-PSRemoting -Force -SkipNetworkProfileCheck | Out-Null
Write-Ok "WinRM service running"

Write-Step "Creating self-signed certificate"
$hostname = [System.Net.Dns]::GetHostByName($env:COMPUTERNAME).HostName
$existing = Get-ChildItem Cert:\LocalMachine\My |
    Where-Object { $_.Subject -eq "CN=$hostname" -and $_.NotAfter -gt (Get-Date) } |
    Sort-Object NotAfter -Descending | Select-Object -First 1

if ($existing) {
    $cert = $existing
    Write-Ok "Reusing certificate $($cert.Thumbprint)"
} else {
    $cert = New-SelfSignedCertificate `
        -DnsName $hostname, $env:COMPUTERNAME `
        -CertStoreLocation Cert:\LocalMachine\My `
        -NotAfter (Get-Date).AddYears($CertValidYears) `
        -KeyExportPolicy NonExportable `
        -KeyUsage DigitalSignature, KeyEncipherment `
        -FriendlyName "NetScope WinRM"
    Write-Ok "Created certificate $($cert.Thumbprint)"
}

Write-Step "Configuring HTTPS listener on port 5986"
Get-ChildItem WSMan:\Localhost\Listener |
    Where-Object { $_.Keys -contains 'Transport=HTTPS' } |
    ForEach-Object { Remove-Item -Path $_.PSPath -Recurse -Force }

New-Item -Path WSMan:\LocalHost\Listener -Transport HTTPS -Address * `
    -CertificateThumbPrint $cert.Thumbprint -Force | Out-Null
Write-Ok "Listener registered"

Write-Step "Configuring firewall"
$ruleName = "NetScope WinRM HTTPS (5986)"
Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue |
    Remove-NetFirewallRule
$params = @{
    DisplayName = $ruleName; Direction = 'Inbound'; Action = 'Allow'
    Protocol = 'TCP'; LocalPort = 5986; Profile = 'Any'
}
if ($AllowedIp) { $params['RemoteAddress'] = $AllowedIp }
New-NetFirewallRule @params | Out-Null
Write-Ok $(if ($AllowedIp) { "Restricted to $AllowedIp" } else { "Open to all (consider -AllowedIp)" })

Write-Step "Enabling LocalAccountTokenFilterPolicy"
# Without this, local admin accounts get a filtered token over the network
# and every administrative command silently fails with Access Denied.
New-ItemProperty `
    -Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' `
    -Name LocalAccountTokenFilterPolicy -Value 1 -PropertyType DWord -Force | Out-Null
Write-Ok "Policy set"

Write-Step "Hardening WinRM"
Set-Item WSMan:\localhost\Service\Auth\Basic         -Value $false
Set-Item WSMan:\localhost\Service\AllowUnencrypted   -Value $false
Set-Item WSMan:\localhost\Service\Auth\Negotiate     -Value $true
Set-Item WSMan:\localhost\MaxTimeoutms               -Value 180000
Write-Ok "Basic auth disabled, encryption required"

Write-Step "Removing the plaintext HTTP listener"
Get-ChildItem WSMan:\Localhost\Listener |
    Where-Object { $_.Keys -contains 'Transport=HTTP' } |
    ForEach-Object { Remove-Item -Path $_.PSPath -Recurse -Force }
Write-Ok "Port 5985 listener removed"

Restart-Service WinRM
Start-Sleep -Seconds 2

$fp = (Get-ChildItem Cert:\LocalMachine\My |
       Where-Object Thumbprint -eq $cert.Thumbprint)
$sha256 = [System.BitConverter]::ToString(
    [System.Security.Cryptography.SHA256]::Create().ComputeHash($fp.RawData)
).Replace('-', '').ToLower()

Write-Host "`n────────────────────────────────────────────────────────" -ForegroundColor White
Write-Host " NetScope WinRM setup complete" -ForegroundColor Green
Write-Host "────────────────────────────────────────────────────────"
Write-Host " Host         : $hostname"
Write-Host " Endpoint     : https://$($hostname):5986/wsman"
Write-Host " Transport    : NTLM over TLS"
Write-Host " SHA-256 pin  : $sha256"
Write-Host "────────────────────────────────────────────────────────"
Write-Host " Enter this fingerprint in NetScope when adding the device."
Write-Host " Use a LOCAL administrator account for credentials.`n"
