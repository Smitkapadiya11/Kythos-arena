# Makes the upload key that signs every Play Store build. Run once, then back the file up.
# powershell -ExecutionPolicy Bypass -File make-release-key.ps1
param(
  [string]$Keytool = "E:\Android\jdk-17\bin\keytool.exe",
  [string]$KeyFile = (Join-Path $HOME "KythosKeys\kythos-upload.keystore")
)
$ErrorActionPreference = "Stop"
if (Test-Path $KeyFile) { throw "A key already exists at $KeyFile. Keep it: a new key cannot sign updates to the same game." }
if (-not (Test-Path $Keytool)) { throw "keytool not found at $Keytool" }
New-Item -ItemType Directory -Force (Split-Path $KeyFile) | Out-Null
Write-Host "Choose a password of at least 6 letters and numbers (no symbols). Write it down now."
& $Keytool -genkeypair -keystore $KeyFile -alias kythos -keyalg RSA -keysize 4096 -validity 10000 -dname "CN=Snow Fight, O=KAPADIYA TECH LABS, L=Surat, ST=Gujarat, C=IN"
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $KeyFile)) { throw "The key was not made." }
Write-Host "Key saved at $KeyFile"
Write-Host "Copy it to a USB drive or private cloud folder. Never send it to anyone or put it in the GitHub repo."
