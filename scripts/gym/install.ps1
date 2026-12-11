<#
  Leo Fitness Studio - check-in software installer. Works with NO internet.
  Right-click this file > "Run with PowerShell", or:
    powershell -ExecutionPolicy Bypass -File install.ps1
  Safe to run again (for example after an update): existing member data is kept.
#>
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$want = (Get-Content PYTHON_VERSION.txt -ErrorAction SilentlyContinue) -as [string]
if (-not $want) { $want = "3.14" }

function Step($n, $text) { Write-Host ""; Write-Host "[$n/6] $text" -ForegroundColor Yellow }

Step 1 "Checking Python $want"
$py = $null
try { & py "-$want" --version | Out-Null; if ($LASTEXITCODE -eq 0) { $py = @("py", "-$want") } } catch {}
if (-not $py) {
  Write-Host "Python $want was not found." -ForegroundColor Red
  Write-Host "Install it from the pen drive (python-$want.x-amd64.exe), tick 'Add python.exe to PATH', then run this again."
  Read-Host "Press Enter to close"
  exit 1
}

Step 2 "Installing the software (offline)"
if (-not (Test-Path ".venv\Scripts\python.exe")) {
  & $py[0] $py[1] -m venv .venv
}
$vpy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $vpy -m pip install --quiet --no-index --find-links wheels -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Package install failed" }

Step 3 "Creating settings file"
if (-not (Test-Path ".env")) {
  $bytes = New-Object byte[] 48
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  $key = [Convert]::ToBase64String($bytes)
  @(
    "SECRET_KEY=$key",
    "HOST=127.0.0.1",
    "PORT=8000"
  ) | Set-Content ".env" -Encoding ascii
  Write-Host "Created .env with a new secret key."
} else {
  Write-Host ".env already exists, keeping it."
}

Step 4 "Preparing the database"
Push-Location backend
& $vpy -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "Database setup failed" }
& $vpy -m app.cli seed-defaults
Pop-Location

Step 5 "Owner account"
$hasUser = & $vpy -c "import sys; sys.path.insert(0, 'backend'); from app.database import SessionLocal; from app.models import User; from sqlalchemy import select; s = SessionLocal(); print('yes' if s.scalar(select(User).limit(1)) else 'no')"
if ($hasUser -eq "no") {
  Write-Host "Create the owner's login. You can add front-desk staff later inside the app."
  $email = Read-Host "Owner email"
  $name = Read-Host "Owner name"
  $pin = Read-Host "Owner PIN for unlocking the staff pages (4-6 digits)"
  Push-Location backend
  & $vpy -m app.cli create-admin --email $email --name $name --pin $pin
  Pop-Location
} else {
  Write-Host "An account already exists, skipping."
}

Step 6 "Shortcuts"
$shell = New-Object -ComObject WScript.Shell
$target = Join-Path $PSScriptRoot "start-leo.bat"
foreach ($dir in @([Environment]::GetFolderPath("Startup"), [Environment]::GetFolderPath("Desktop"))) {
  $lnk = $shell.CreateShortcut((Join-Path $dir "Leo Check-in.lnk"))
  $lnk.TargetPath = $target
  $lnk.WorkingDirectory = $PSScriptRoot
  $lnk.WindowStyle = 7
  $lnk.Save()
}
Write-Host "Added 'Leo Check-in' to the Desktop and to Startup (opens when Windows starts)."

Write-Host ""
Write-Host "All done. Double-click 'Leo Check-in' on the Desktop to start." -ForegroundColor Green
Write-Host "First time: tap 'Set up with staff PIN' on the entrance screen and enter the owner PIN."
Read-Host "Press Enter to close"