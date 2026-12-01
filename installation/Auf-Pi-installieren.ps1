# Installiert den Haushaltsplan auf dem Raspberry Pi, auf dem Home
# Assistant als Docker-Container laeuft.
#
# Aufruf (Benutzername ist der SSH-Login auf dem Pi):
#   .\Auf-Pi-installieren.ps1 -Benutzer julian
#
# Es wird zweimal nach dem Passwort gefragt: einmal fuers Kopieren,
# einmal fuers Ausfuehren. Das Passwort sieht nur der Pi.

param(
    [Parameter(Mandatory = $true)]
    [string]$Benutzer,

    [string]$Adresse = "192.168.178.28",

    # Nur noetig, falls das Skript den Container nicht selbst erkennt
    [string]$Container = ""
)

$ErrorActionPreference = "Stop"
$hier    = Split-Path -Parent $MyInvocation.MyCommand.Path
$projekt = Split-Path -Parent $hier
$paket   = Join-Path $hier "haushaltsplan-paket.tgz"
$skript  = Join-Path $hier "auf-pi-installieren.sh"

if (-not (Test-Path $skript)) { throw "Datei fehlt: $skript" }

# Paket immer frisch packen. Ein mitgeliefertes Paket wuerde veralten,
# sobald sich am Code etwas aendert - und niemand merkt es.
Write-Host "Paket wird gepackt..." -ForegroundColor Green
if (Test-Path $paket) { Remove-Item $paket -Force }
Push-Location $projekt
try {
    # Nur die Integration. Karten und Design stecken darin.
    & tar -czf $paket --exclude="__pycache__" --exclude="*.pyc" `
        "custom_components/haushaltsplan"
    if ($LASTEXITCODE -ne 0) { throw "Packen fehlgeschlagen (Exitcode $LASTEXITCODE)." }
} finally { Pop-Location }
if (-not (Test-Path $paket)) { throw "Paket wurde nicht erzeugt." }

Write-Host ""
Write-Host "Haushaltsplan auf $Adresse installieren" -ForegroundColor Cyan
Write-Host "---------------------------------------------"
Write-Host "Ziel:      $Benutzer@$Adresse"
Write-Host "Paket:     $([math]::Round((Get-Item $paket).Length/1KB)) KB"
Write-Host ""
Write-Host "Es wird gleich zweimal nach dem Passwort gefragt." -ForegroundColor Yellow
Write-Host ""

Write-Host "[1/2] Dateien uebertragen..." -ForegroundColor Green
& scp $paket $skript "${Benutzer}@${Adresse}:~/"
if ($LASTEXITCODE -ne 0) { throw "Uebertragung fehlgeschlagen (Exitcode $LASTEXITCODE)." }

Write-Host ""
Write-Host "[2/2] Installation auf dem Pi ausfuehren..." -ForegroundColor Green
& ssh -t "${Benutzer}@${Adresse}" "bash ~/auf-pi-installieren.sh $Container"
$code = $LASTEXITCODE

Write-Host ""
if ($code -eq 0) {
    Write-Host "Fertig." -ForegroundColor Green
    Write-Host ""
    Write-Host "Weiter im Browser unter http://home-assistant.internal/ :"
    Write-Host "  Einstellungen -> Geraete & Dienste -> Integration hinzufuegen"
    Write-Host "  -> Haushaltsplan"
} else {
    Write-Host "Die Installation ist nicht sauber durchgelaufen (Exitcode $code)." -ForegroundColor Red
    Write-Host "Die Meldungen oben sagen, woran es lag."
}
Write-Host ""
