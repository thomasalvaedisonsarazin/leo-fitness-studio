# Installing Leo Check-in on the gym laptop

The software runs entirely on this one laptop. It needs **no internet and no Wi-Fi**.
All member data stays on the laptop, in the `data` folder.

## What you need on the pen drive

1. `LeoCheckin-1.0.0.zip`, made with `scripts\make-release.ps1`
2. The Python installer, `python-3.14.x-amd64.exe` from python.org (same version as in `PYTHON_VERSION.txt`)
3. An empty folder named **`LEO-BACKUP`** on the pen drive. Backups are copied here.

## Install (about 10 minutes, one time)

1. Run the Python installer. On the first screen tick **"Add python.exe to PATH"**, then click **Install Now**.
2. Copy the zip to `C:\LeoCheckin\` and extract it there (right-click, Extract All).
3. Open the folder, right-click **`install.ps1`**, and choose **Run with PowerShell**.
   - If Windows blocks it, open PowerShell in the folder and run:
     `powershell -ExecutionPolicy Bypass -File install.ps1`
4. The installer asks for the owner's email, name, a **PIN** (4 to 6 digits) and a password.
5. Double-click **Leo Check-in** on the Desktop. The entrance screen opens full-screen.
6. First time only: tap **Set up with staff PIN** and enter the owner PIN.
   This laptop is now the entrance screen.

## Laptop settings (important)

Without these, the laptop sleeps and members can't check in.

| Setting | Where | Value |
|---|---|---|
| Sleep when plugged in | Settings, System, Power | **Never** |
| Screen off when plugged in | Settings, System, Power | 30 minutes or Never |
| Closing the lid (plugged in) | Control Panel, Power Options, "Choose what closing the lid does" | **Do nothing** |
| Windows Update active hours | Settings, Windows Update, Advanced options | **6 AM to 10 PM**, so it never restarts during gym hours |
| Date and time | Settings, Time & language | Check it is correct. The software shows it on the Today page every day. |

The software starts by itself when Windows starts.

## Daily use

- **Members** type their ID on the keypad (just the number, like `12`, also works) and press Enter.
  They do it again on the way out.
- **Staff**: press **Ctrl+Shift+L** (or tap the logo 5 times) and enter your PIN to open the staff pages.
  They lock back to the entrance screen after 5 minutes without use, or when you press **Lock and show entrance**.
- Each morning, on the **Today** page, check the date and time and press **Date and time are correct**.

## Backups

- Every night at 10 PM a backup is saved in `C:\LeoCheckin\backups\` (the last 30 days are kept).
- **Plug in the pen drive with the `LEO-BACKUP` folder at least once a week.** The backup is copied to it
  automatically, or press **Settings, Back up now**. The Today page turns orange when it has been more than 7 days.
- If the laptop is lost or broken, the pen drive is the only copy.

### Restoring a backup on a new laptop

1. Install as above.
2. Close the app: close the minimised "Leo Check-in (keep this open)" window.
3. In PowerShell, in `C:\LeoCheckin\backend`:
   `..\.venv\Scripts\python.exe -m app.cli restore E:\LEO-BACKUP\leo-2026-12-11.db`
   (use the newest file on the pen drive).
4. Start Leo Check-in again.

## Updating to a new version

Extract the new zip over `C:\LeoCheckin\` (keep the `data`, `backups` and `.env` that are already there),
then run `install.ps1` again. Member data is kept.

## Fixing problems

| Problem | Fix |
|---|---|
| "The Leo app on this laptop is not responding" | Double-click Leo Check-in on the Desktop. |
| Forgot the owner password | In `C:\LeoCheckin\backend`: `..\.venv\Scripts\python.exe -m app.cli reset-password --email owner@...` |
| Exit the full-screen browser | Alt+F4 |
| "This screen is not set up yet" | Tap Set up with staff PIN and enter a staff PIN. |
