<#
.SYNOPSIS
  Backup copy of IMSI on this laptop (docker-compose.fallback.yml). See fallback/README.md.

.EXAMPLE
  .\fallback\run.ps1 start                              # first time: secrets, build, demo data
  .\fallback\run.ps1 admin -Email ana@example.com -Name "Ana Pérez"
  .\fallback\run.ps1 tunnel                             # public https address while it runs
  .\fallback\run.ps1 status | stop | reset
#>
param(
  [Parameter(Position = 0)]
  [ValidateSet("start", "admin", "tunnel", "status", "stop", "reset")]
  [string]$Command = "start",
  [string]$Email,
  [string]$Name
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$envFile = Join-Path $root ".env.fallback"
$compose = @("compose", "--env-file", ".env.fallback", "-f", "docker-compose.yml", "-f", "docker-compose.fallback.yml", "-p", "imsi-fallback")

function Invoke-Compose { param([string[]]$Arguments) & docker @compose @Arguments; if ($LASTEXITCODE -ne 0) { throw "docker compose $($Arguments -join ' ') falló." } }

function New-Secret([int]$Bytes, [switch]$UrlSafe) {
  $buffer = New-Object byte[] $Bytes
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($buffer)
  $text = [Convert]::ToBase64String($buffer)
  if ($UrlSafe) { $text = $text.Replace("+", "-").Replace("/", "_") }
  return $text
}

function Initialize-EnvFile {
  if (Test-Path $envFile) { return }
  # New secrets for this laptop only: never the server's.
  $values = @{
    "DJANGO_SECRET_KEY"     = (New-Secret 48 -UrlSafe).TrimEnd("=")
    "POSTGRES_PASSWORD"     = (New-Secret 24 -UrlSafe).TrimEnd("=")
    "JWT_SIGNING_KEY"       = (New-Secret 48 -UrlSafe).TrimEnd("=")
    "TOTP_ENCRYPTION_KEY"   = New-Secret 32 -UrlSafe   # Fernet: url-safe base64 of 32 bytes
    "BACKUP_ENCRYPTION_KEY" = New-Secret 32            # base64 of 32 bytes
  }
  $lines = Get-Content (Join-Path $root ".env.fallback.example") | ForEach-Object {
    $line = $_
    foreach ($key in $values.Keys) { if ($line -eq "$key=") { $line = "$key=$($values[$key])" } }
    $line
  }
  [IO.File]::WriteAllLines($envFile, $lines, (New-Object Text.UTF8Encoding $false))
  Write-Host "Creado .env.fallback con secretos nuevos (no se sube a git)."
  Write-Host "Para la IA, escriba la clave en LLM_API_KEY de .env.fallback y ejecute 'start' otra vez."
}

function Wait-Healthy {
  for ($i = 0; $i -lt 60; $i++) {
    try {
      $health = Invoke-RestMethod -Uri "http://localhost:8080/api/health/" -TimeoutSec 3
      if ($health.status -eq "ok") { return }
    } catch { }
    Start-Sleep -Seconds 2
  }
  throw "IMSI no respondió en http://localhost:8080 después de 2 minutos: revise 'docker compose ... logs backend'."
}

switch ($Command) {
  "start" {
    Initialize-EnvFile
    Invoke-Compose @("up", "-d", "--build", "db", "redis", "mailpit", "backend", "worker", "beat", "frontend")
    Wait-Healthy
    # nginx looks up the backend when it starts: restart it so it finds the current one.
    Invoke-Compose @("restart", "frontend")
    Wait-Healthy
    & docker @compose exec -T backend python manage.py seed_demo 2>$null
    if ($LASTEXITCODE -eq 0) { Write-Host "Datos de demostración cargados." }
    else { Write-Host "Los datos de demostración ya estaban (o el catálogo no está vacío)." }
    Write-Host ""
    Write-Host "IMSI de respaldo: http://localhost:8080   Correos: http://localhost:8026"
    Write-Host "Primera vez: cree su cuenta con  .\fallback\run.ps1 admin -Email <correo> -Name ""<nombre>"""
  }
  "admin" {
    if (-not $Email -or -not $Name) { throw "Use: .\fallback\run.ps1 admin -Email <correo> -Name ""<nombre>""" }
    # The initial password is shown here, once, only in this terminal.
    Invoke-Compose @("exec", "-T", "backend", "python", "manage.py", "create_superadmin", "--email", $Email, "--name", $Name)
  }
  "tunnel" {
    Invoke-Compose @("--profile", "tunnel", "up", "-d", "tunnel")
    Write-Host "Esperando la dirección pública…"
    for ($i = 0; $i -lt 30; $i++) {
      $match = (& docker @compose --profile tunnel logs tunnel 2>&1 | Select-String -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" | Select-Object -Last 1)
      if ($match) {
        Write-Host "Dirección pública (vale mientras el portátil y el túnel estén encendidos):"
        Write-Host $match.Matches[0].Value
        return
      }
      if (& docker @compose --profile tunnel logs tunnel 2>&1 | Select-String -Pattern "status 429" -Quiet) {
        # Cloudflare limits quick tunnels per connection: wait and ask for a new one.
        Write-Host "Cloudflare pidió esperar (429). Reintentando en 30 segundos…"
        Start-Sleep -Seconds 30
        Invoke-Compose @("--profile", "tunnel", "up", "-d", "--force-recreate", "tunnel")
      }
      Start-Sleep -Seconds 2
    }
    throw "No apareció la dirección: revise 'docker compose ... logs tunnel' y la conexión a internet."
  }
  "status" { Invoke-Compose @("--profile", "tunnel", "ps") }
  "stop"   { Invoke-Compose @("--profile", "tunnel", "stop") ; Write-Host "Detenido. Los datos se conservan." }
  "reset"  {
    $answer = Read-Host "Esto BORRA los datos de la copia de respaldo (no los del servidor). Escriba BORRAR para seguir"
    if ($answer -ne "BORRAR") { Write-Host "Cancelado."; return }
    Invoke-Compose @("--profile", "tunnel", "down", "-v")
    Write-Host "Borrado. '.\fallback\run.ps1 start' lo crea de nuevo (.env.fallback se conserva)."
  }
}
