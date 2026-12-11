<#
  Builds an OFFLINE install folder for the gym laptop. Run this on a PC WITH internet.

    powershell -ExecutionPolicy Bypass -File scripts\make-release.ps1

  Output: release\LeoCheckin\ and release\LeoCheckin-<version>.zip
  Copy the zip to a pen drive together with the Python installer
  (python-3.14.x-amd64.exe from python.org). The gym laptop needs nothing else.

  The Python packages are downloaded here as "wheels" for the SAME Python version the
  gym laptop will have (default 3.14), so the install there needs no internet.
  This PC does not need that Python version: pip downloads packages built for it.
#>
param([string]$PyVersion = "3.14")
$ErrorActionPreference = "Stop"

$root = Split-Path $PSScriptRoot -Parent
$rel = Join-Path $root "release"
$out = Join-Path $rel "LeoCheckin"

$pyexe = Join-Path $root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $pyexe)) { throw "Set up backend\.venv first (see README)." }

if (Test-Path $rel) { Remove-Item -Recurse -Force $rel }
New-Item -ItemType Directory -Force "$out\backend", "$out\frontend" | Out-Null

Write-Host "1/4 Building the screens (frontend)..."
Push-Location (Join-Path $root "frontend")
npm ci --no-fund --no-audit
if ($LASTEXITCODE -ne 0) { throw "npm ci failed" }
npm run build
if ($LASTEXITCODE -ne 0) { throw "frontend build failed" }
Pop-Location

Write-Host "2/4 Copying the app..."
Copy-Item -Recurse "$root\backend\app" "$out\backend\app"
Copy-Item -Recurse "$root\backend\alembic" "$out\backend\alembic"
Copy-Item "$root\backend\alembic.ini" "$out\backend\"
Copy-Item -Recurse "$root\frontend\dist" "$out\frontend\dist"
Get-ChildItem $out -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force

Write-Host "3/4 Downloading Python packages for Python $PyVersion (offline install)..."
$req = Join-Path $out "requirements.txt"
& $pyexe "$PSScriptRoot\requirements_from_pyproject.py" "$root\backend\pyproject.toml" | Out-File $req -Encoding ascii
& $pyexe -m pip download --quiet --only-binary=:all: --platform win_amd64 --python-version $PyVersion -r $req -d "$out\wheels"
if ($LASTEXITCODE -ne 0) { throw "Downloading packages failed" }

Write-Host "4/4 Adding install scripts and guide..."
Copy-Item "$PSScriptRoot\gym\*" $out
Copy-Item "$root\docs\INSTALL-GYM-PC.md" $out
Set-Content (Join-Path $out "PYTHON_VERSION.txt") $PyVersion -Encoding ascii

$version = (Select-String -Path "$root\backend\app\config.py" -Pattern 'VERSION: str = "(.+)"').Matches[0].Groups[1].Value
$zip = Join-Path $rel "LeoCheckin-$version.zip"
Compress-Archive -Path "$out\*" -DestinationPath $zip
Write-Host ""
Write-Host "Done: $zip"
Write-Host "Put it on a pen drive with python-$PyVersion.x-amd64.exe and follow INSTALL-GYM-PC.md."
