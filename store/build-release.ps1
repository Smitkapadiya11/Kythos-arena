# Builds the signed .aab for Google Play and files it by version.
# powershell -ExecutionPolicy Bypass -File build-release.ps1
param(
  [string]$Project = (Join-Path $HOME "Documents\KythosArena\repo\godot"),
  [string]$Out     = (Join-Path $HOME "Documents\KythosArena\play-store\releases"),
  [string]$KeyFile = (Join-Path $HOME "KythosKeys\kythos-upload.keystore"),
  [string]$Godot   = "",
  [string]$Jarsigner = "E:\Android\jdk-17\bin\jarsigner.exe",
  [string]$Preset  = "Google Play"
)
$ErrorActionPreference = "Stop"
if (-not $Godot) {
  $found = Get-ChildItem "E:\Godot" -Filter "*console*.exe" -Recurse | Select-Object -First 1
  if (-not $found) { throw "Godot console program not found in E:\Godot" }
  $Godot = $found.FullName
}
if (-not (Test-Path $KeyFile)) { throw "No release key at $KeyFile. Run make-release-key.ps1 first." }

# Settings of the Google Play preset only
$cfg = Get-Content (Join-Path $Project "export_presets.cfg") -Raw
$found = $false
foreach ($part in ($cfg -split '(?m)^(?=\[preset\.\d+\]\s*$)')) {
  if ($part -match ('(?m)^name="' + [regex]::Escape($Preset) + '"')) { $cfg = $part; $found = $true; break }
}
if (-not $found) { throw "The Godot project has no '$Preset' export preset yet." }
if ($cfg -notmatch '(?m)^gradle_build/export_format=1') { throw "The '$Preset' preset must export an AAB." }
$code = [regex]::Match($cfg, '(?m)^version/code=(\d+)').Groups[1].Value
$name = [regex]::Match($cfg, '(?m)^version/name="([^"]+)"').Groups[1].Value
if (-not $code -or -not $name) { throw "The '$Preset' preset needs a version code and name." }

New-Item -ItemType Directory -Force $Out | Out-Null
$used = Get-ChildItem $Out -Filter "KythosArena-*.aab" | ForEach-Object { if ($_.Name -match '-code(\d+)\.aab$') { [int]$Matches[1] } }
$last = ($used | Measure-Object -Maximum).Maximum
if ($last -and [int]$code -le $last) { throw "Version code $code was already built. Raise version/code above $last in the '$Preset' preset." }

$file = Join-Path $Out "KythosArena-$name-code$code.aab"
$secure = Read-Host "Release key password" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
  $env:GODOT_ANDROID_KEYSTORE_RELEASE_PATH = $KeyFile
  $env:GODOT_ANDROID_KEYSTORE_RELEASE_USER = "kythos"
  $env:GODOT_ANDROID_KEYSTORE_RELEASE_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
  & $Godot --headless --path $Project --export-release $Preset $file
  $godotExit = $LASTEXITCODE
} finally {
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
  Remove-Item Env:GODOT_ANDROID_KEYSTORE_RELEASE_* -ErrorAction SilentlyContinue
}
if ($godotExit -ne 0 -or -not (Test-Path $file)) {
  if (Test-Path $file) { Remove-Item $file }
  throw "Godot did not make the file. Read the messages above."
}
$check = (& $Jarsigner -verify $file | Out-String)
if ($check -notmatch 'jar verified') { Remove-Item $file; throw "The file is not signed correctly." }
$mb = [math]::Round((Get-Item $file).Length / 1MB)
Write-Host "Ready to upload: $file ($mb MB, version $name, code $code)"
