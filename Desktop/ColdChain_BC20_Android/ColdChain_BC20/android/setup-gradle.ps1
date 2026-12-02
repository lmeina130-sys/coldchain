$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$version = '8.9'
$base = "https://services.gradle.org/distributions/gradle-$version-bin.zip"
$dir = Join-Path $env:LOCALAPPDATA "ColdChainGradle"
New-Item -ItemType Directory -Force $dir | Out-Null
$zip = Join-Path $dir "gradle-$version-bin.zip"
$exe = Join-Path $dir "gradle-$version\bin\gradle.bat"
if (!(Test-Path $exe)) {
    Invoke-WebRequest $base -OutFile $zip
    $expected = (Invoke-RestMethod "$base.sha256").Trim()
    if ((Get-FileHash $zip -Algorithm SHA256).Hash.ToLower() -ne $expected.ToLower()) { throw 'Gradle checksum mismatch' }
    Expand-Archive -Force $zip $dir
}
& $exe wrapper --gradle-version $version --distribution-type bin
if ($LASTEXITCODE -ne 0) { throw 'Gradle wrapper generation failed' }
Write-Host 'Wrapper ready. Run .\gradlew.bat :app:assembleDebug or open this folder in Android Studio.'
