<#
 TKYS istemci kurulum paketini olusturur (Windows'ta, proje klasorunden):

   .\paketleme\istemci_paketi_olustur.ps1 -Sertifika "$HOME\Desktop\sertifika.pem"
   .\paketleme\istemci_paketi_olustur.ps1 -Sertifika "$HOME\Desktop\sertifika.pem" -SunucuAdresi "https://172.24.4.66:8443"

 Gerekenler: proje sanal ortami (pip install -r requirements.txt), PyInstaller (pip install pyinstaller),
 Inno Setup 6.3+ veya 7 (ISCC.exe). Cikti: paketleme\cikti\TKYS_Kurulum_<surum>.exe
 Not: Dosya bilerek ASCII (Turkce karakter yok): Windows PowerShell 5.1 BOM'suz UTF-8 dosyayi bozar.
#>
param(
    [Parameter(Mandatory = $true)][string]$Sertifika,
    [string]$SunucuAdresi = "https://172.24.4.66:8443",
    [string]$Python = "python"
)
$ErrorActionPreference = "Stop"
function Adim($m) { Write-Host "`n== $m" -ForegroundColor Cyan }
function Hata($m) { throw "HATA: $m" }

$kok = Split-Path -Parent $PSScriptRoot
Set-Location $kok
$pk = Join-Path $kok "paketleme"

Adim "Surum okunuyor"
$eslesme = Select-String -Path "client\surum.py" -Pattern '^SURUM\s*=\s*"([^"]+)"'
if (-not $eslesme) { Hata "client\surum.py icinde SURUM bulunamadi" }
$surum = $eslesme.Matches[0].Groups[1].Value
Write-Host "Surum: $surum"

Adim "Girdiler kontrol ediliyor"
if ($SunucuAdresi -notmatch '^https?://') { Hata "SunucuAdresi http:// ya da https:// ile baslamali: $SunucuAdresi" }
if (-not (Test-Path $Sertifika)) { Hata "Sertifika dosyasi yok: $Sertifika" }
$sertMetin = Get-Content $Sertifika -Raw
if ($sertMetin -notmatch '-----BEGIN CERTIFICATE-----') { Hata "Dosya bir PEM sertifikasi degil: $Sertifika" }
if ($sertMetin -match 'PRIVATE KEY') { Hata "Dosyada ozel anahtar var! Yalnizca herkese acik sertifika (.pem) verin." }
& $Python -m PyInstaller --version | Out-Null
if ($LASTEXITCODE -ne 0) { Hata "PyInstaller kurulu degil: $Python -m pip install pyinstaller" }
$iscc = @(
    "$env:ProgramFiles\Inno Setup 7\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 7\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { Hata "Inno Setup (6.3+ veya 7) bulunamadi (ISCC.exe). https://jrsoftware.org/isdl.php adresinden kurun." }
Write-Host "Inno Setup: $iscc"

Adim "Eski cikti temizleniyor"
foreach ($k in "build", "dist", "hazir", "cikti") {
    $yol = Join-Path $pk $k
    if (Test-Path $yol) { Remove-Item $yol -Recurse -Force }
}

Adim "Uygulama derleniyor (PyInstaller)"
& $Python -m PyInstaller (Join-Path $pk "TKYS.spec") --noconfirm --distpath (Join-Path $pk "dist") --workpath (Join-Path $pk "build")
if ($LASTEXITCODE -ne 0) { Hata "PyInstaller basarisiz" }
if (-not (Test-Path (Join-Path $pk "dist\TKYS\TKYS.exe"))) { Hata "TKYS.exe olusmadi" }
if (-not (Test-Path (Join-Path $pk "dist\TKYS\_internal\client\assets\tkys_travma_logo.png"))) { Hata "client\assets pakete girmemis" }

Adim "Ayar ve sertifika hazirlaniyor"
$hazir = Join-Path $pk "hazir"
New-Item -ItemType Directory -Force $hazir | Out-Null
Copy-Item $Sertifika (Join-Path $hazir "sertifika.pem") -Force
$ayar = "; TKYS istemci ayarlari. Sunucu adresi degisirse yalnizca bu dosya duzeltilir.`r`n[sunucu]`r`nadres = $SunucuAdresi`r`nsertifika = sertifika.pem`r`n"
[System.IO.File]::WriteAllText((Join-Path $hazir "ayarlar.ini"), $ayar, (New-Object System.Text.UTF8Encoding($false)))

Adim "Kurulum paketi olusturuluyor (Inno Setup)"
& $iscc "/DSurum=$surum" (Join-Path $pk "kurulum.iss")
if ($LASTEXITCODE -ne 0) { Hata "Inno Setup basarisiz" }

$cikti = Join-Path $pk "cikti\TKYS_Kurulum_$surum.exe"
if (-not (Test-Path $cikti)) { Hata "Kurulum dosyasi olusmadi: $cikti" }
$hash = (Get-FileHash $cikti -Algorithm SHA256).Hash
Adim "Hazir"
Write-Host "Kurulum dosyasi : $cikti"
Write-Host "Boyut           : $([math]::Round((Get-Item $cikti).Length / 1MB, 1)) MB"
Write-Host "SHA256          : $hash"
Write-Host "Sunucu adresi   : $SunucuAdresi"
Write-Host "`nSonraki adim: temiz bir bilgisayarda kurup deneyin (docs\deployment\Istemci_Kurulum_Paketi.md, bolum 4)."
