@echo off
rem SSH into the old laptop's Windows 7, for looking after it from the main
rem computer through the virtual machine (deploy/laptop/OPERATOR.md):
rem
rem   main computer --Tailscale--> langsite (the VM) --> 10.0.2.2 = this Windows
rem
rem The SSH server listens only on 127.0.0.1: nothing on the home network or
rem the internet can reach it; only the virtual machine can (VirtualBox
rem sends its 10.0.2.2 to this computer's 127.0.0.1). It takes only the key
rem of the main computer, no passwords, for a user of its own, "langops".
rem
rem Before running it (as administrator):
rem  1. OpenSSH for Windows 8.1 (github.com/PowerShell/Win32-OpenSSH/releases,
rem     v8.1.0.0p1-Beta, OpenSSH-Win64.zip: 10.x does not run on Windows 7)
rem     unpacked so that this exists:
rem       C:\Program Files\OpenSSH\sshd.exe
rem  2. The main computer's public key (C:\Users\<you>\.ssh\id_ed25519.pub)
rem     saved next to this file as main-pc.pub.
setlocal
set OSSH=C:\Program Files\OpenSSH
set DATA=%ProgramData%\ssh
cd /d "%~dp0"

if not exist "%OSSH%\sshd.exe" (echo Not found: %OSSH%\sshd.exe & goto :end)
if not exist "main-pc.pub" (echo Not found: main-pc.pub next to this file & goto :end)

echo The service...
powershell -NoProfile -ExecutionPolicy Bypass -File "%OSSH%\install-sshd.ps1"
rem Windows 7 has PowerShell 2.0, on which install-sshd.ps1 stops before it
rem makes the service: make it here then.
sc query sshd >nul 2>&1 || sc create sshd binPath= "\"%OSSH%\sshd.exe\"" start= auto DisplayName= "OpenSSH SSH Server"
if not exist "%DATA%" mkdir "%DATA%"
"%OSSH%\ssh-keygen.exe" -A

echo Settings: only 127.0.0.1, only keys...
(
  echo ListenAddress 127.0.0.1
  echo Port 22
  echo PasswordAuthentication no
  echo PubkeyAuthentication yes
  echo AllowUsers langops
  echo AuthorizedKeysFile __PROGRAMDATA__/ssh/administrators_authorized_keys
  echo Subsystem sftp sftp-server.exe
) > "%DATA%\sshd_config"

echo The key of the main computer...
copy /y "main-pc.pub" "%DATA%\administrators_authorized_keys" >nul
rem The keys made from this account carry it as owner and in their ACL: sshd,
rem running as SYSTEM, then finds them "too open" and stops. Only SYSTEM and
rem the administrators may have them.
for %%F in ("%DATA%\ssh_host_*" "%DATA%\administrators_authorized_keys") do (
  icacls "%%~F" /inheritance:r /grant *S-1-5-32-544:F /grant *S-1-5-18:F >nul
  icacls "%%~F" /setowner *S-1-5-18 >nul
  icacls "%%~F" /remove "%USERNAME%" >nul
)

echo The user "langops" (administrator, key only; its password is random and never used)...
net user langops >nul 2>&1 || net user langops "Lo-%RANDOM%%RANDOM%-%RANDOM%x" /add /passwordchg:no >nul
rem The Administrators group by its SID: its name depends on the language of Windows.
for /f "tokens=2 delims==" %%G in ('wmic group where "SID='S-1-5-32-544'" get Name /value') do (
  for /f "delims=" %%H in ("%%G") do net localgroup "%%H" langops /add >nul 2>&1
)
rem Not shown on the log-in screen.
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon\SpecialAccounts\UserList" /v langops /t REG_DWORD /d 0 /f >nul

sc config sshd start= auto >nul
net stop sshd >nul 2>&1
net start sshd
if errorlevel 1 (
  echo The service does not start here: sshd runs as a SYSTEM task at start-up instead.
  sc config sshd start= disabled >nul
  schtasks /create /f /tn "sshd" /sc onstart /ru SYSTEM /rl HIGHEST /tr "\"%OSSH%\sshd.exe\"" >nul
  schtasks /run /tn "sshd"
)

echo.
echo Done. From the main computer:  ssh -J andriy@langsite langops@10.0.2.2
:end
pause
