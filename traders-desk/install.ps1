# Sets up the trader's desk: checks Python, adds what is missing, puts an icon on the desktop, opens it.
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    Write-Host "Python isn't installed on this computer. This has to run on the laptop that runs the Turtle bot." -ForegroundColor Yellow
    exit 1
}
$python = (& py -c "import sys; print(sys.executable)").Trim()
foreach ($p in "numpy", "pandas", "MetaTrader5") {
    & $python -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('$p') else 1)"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Adding $p..."
        & $python -m pip install --quiet $p
        if ($LASTEXITCODE -ne 0) { Write-Host "Couldn't add $p. Copy the lines above to Claude." -ForegroundColor Yellow; exit 1 }
    }
}
# close an older copy of the desk (only the desk, never the bot)
Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
    $old = Get-CimInstance Win32_Process -Filter "ProcessId=$($_.OwningProcess)"
    if ($old.CommandLine -like "*desk.py*") { Stop-Process -Id $old.ProcessId; Start-Sleep 1 }
}
$pythonw = Join-Path (Split-Path $python) "pythonw.exe"
if (-not (Test-Path $pythonw)) { $pythonw = $python }
$link = Join-Path ([Environment]::GetFolderPath("Desktop")) "Trader's desk.lnk"
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$s.TargetPath = $pythonw
$s.Arguments = '"' + (Join-Path $here "desk.py") + '"'
$s.WorkingDirectory = $here
$s.IconLocation = Join-Path $here "desk.ico"
$s.Save()
Start-Process $link
Write-Host "Done. The desk is opening, and there is a Trader's desk icon on your desktop." -ForegroundColor Green
