@echo off
cd /d "%~dp0"
set "APPDIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=$env:APPDIR; $s=(New-Object -ComObject WScript.Shell).CreateShortcut([IO.Path]::Combine([Environment]::GetFolderPath('Desktop'),'Zidan Assistant.lnk')); $s.TargetPath=$d+'start.bat'; $s.WorkingDirectory=$d; $s.IconLocation=$d+'assets\app.ico'; $s.WindowStyle=7; $s.Save()" && echo Shortcut created on the desktop.
pause
