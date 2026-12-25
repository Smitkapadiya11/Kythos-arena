# Builds the signed .aab for Google Play from the Unity project and files it by version.
# Close the project in Unity first, then: powershell -ExecutionPolicy Bypass -File build-release.ps1
param(
  [string]$Project = (Join-Path $HOME "Documents\KythosArena\unity\SnowFight"),
  [string]$Out     = (Join-Path $HOME "Documents\KythosArena\play-store\releases"),
  [string]$KeyFile = (Join-Path $HOME "KythosKeys\kythos-upload.keystore"),
  [string]$Alias   = "kythos",
  [string]$Unity   = "",
  [string]$Jarsigner = "E:\Android\jdk-17\bin\jarsigner.exe"
)
$ErrorActionPreference = "Stop"
if (-not (Test-Path $KeyFile)) { throw "No release key at $KeyFile. Run make-release-key.ps1 first." }

$setup = Get-Content (Join-Path $Project "Assets/Game/Editor/Setup.cs") -Raw
if ($setup -notmatch 'static void Bundle\s*\(') { throw "The Unity project has no Play Store build step (SnowFight.Setup.Bundle) yet." }
$name = [regex]::Match($setup, 'Version\s*=\s*"([^"]+)"').Groups[1].Value
if (-not $name) { throw "No version number found in Setup.cs." }

if (-not $Unity) {
  $editor = [regex]::Match((Get-Content (Join-Path $Project "ProjectSettings/ProjectVersion.txt") -Raw), 'm_EditorVersion:\s*(\S+)').Groups[1].Value
  $Unity = "C:\Program Files\Unity\Hub\Editor\$editor\Editor\Unity.exe"
}
if (-not (Test-Path $Unity)) { throw "Unity not found at $Unity. Pass its path with -Unity." }

# Google Play refuses a version code it has seen before, so each build takes the next one,
# never lower than the code in Setup.cs.
$first = [regex]::Match($setup, 'const int Code\s*=\s*(\d+)').Groups[1].Value
New-Item -ItemType Directory -Force $Out | Out-Null
$used = Get-ChildItem $Out -Filter "SnowFight-*.aab" | ForEach-Object { if ($_.Name -match '-code(\d+)\.aab$') { [int]$Matches[1] } }
$last = ($used | Measure-Object -Maximum).Maximum
$code = [math]::Max([int]$last + 1, [math]::Max(1, [int]("0$first")))
$file = Join-Path $Out "SnowFight-$name-code$code.aab"
$log = Join-Path $Out "last-build.log"

$secure = Read-Host "Release key password" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
  $env:KEY_FILE = $KeyFile
  $env:KEY_ALIAS = $Alias
  $env:KEY_PASS = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
  Write-Host "Building version $name, code $code. This can take several minutes."
  $unityArgs = @("-batchmode", "-quit", "-projectPath", "`"$Project`"", "-buildTarget", "Android", "-executeMethod", "SnowFight.Setup.Bundle", "-out", "`"$file`"", "-code", "$code", "-logFile", "`"$log`"")
  $run = Start-Process -FilePath $Unity -ArgumentList $unityArgs -Wait -PassThru
  $unityExit = $run.ExitCode
} finally {
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
  Remove-Item Env:KEY_FILE, Env:KEY_ALIAS, Env:KEY_PASS -ErrorAction SilentlyContinue
}
if ($unityExit -ne 0 -or -not (Test-Path $file)) {
  if (Test-Path $file) { Remove-Item $file }
  throw "Unity did not make the file. Close the project in Unity if it is open, then read $log"
}
$check = (& $Jarsigner -verify -verbose -certs $file | Out-String)
if ($check -notmatch 'jar verified') { Remove-Item $file; throw "The file is not signed." }
if ($check -match 'CN=Android Debug') { Remove-Item $file; throw "The file is signed with the test key, which Google Play refuses." }
$mb = [math]::Round((Get-Item $file).Length / 1MB)
Write-Host "Ready to upload: $file ($mb MB, version $name, code $code)"
