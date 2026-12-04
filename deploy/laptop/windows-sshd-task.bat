@echo off
rem The SSH server of the old laptop's Windows 7, run as a SYSTEM task at
rem start-up (the sshd service of OpenSSH 8.1 does not start there): take
rem away the 72-hour limit that Task Scheduler puts on every task, and log at
rem INFO instead of DEBUG. Safe to run through SSH itself: the changes are
rem made by a separate SYSTEM task, so the session that starts them may drop
rem for a few seconds while sshd restarts; connect again after half a minute.
rem
rem   ssh -J andriy@langsite langops@10.0.2.2 "C:\ProgramData\ssh\windows-sshd-task.bat"
rem   (copy it there first, or run it from wherever it is, as an administrator)
setlocal
set DATA=%ProgramData%\ssh

rem The log level (sshd reads it when it starts).
powershell -NoProfile -Command "(Get-Content '%DATA%\sshd_config') -replace 'LogLevel DEBUG','LogLevel INFO' | Set-Content -Encoding ASCII '%DATA%\sshd_config'"

rem The task's definition without the time limit (UTF-16, as its header says).
schtasks /query /tn "sshd" /xml > "%DATA%\sshd-task.xml" || (echo No task "sshd" & goto :end)
powershell -NoProfile -Command "(Get-Content '%DATA%\sshd-task.xml') -replace '<ExecutionTimeLimit>[^<]*</ExecutionTimeLimit>','<ExecutionTimeLimit>PT0S</ExecutionTimeLimit>' | Set-Content -Encoding Unicode '%DATA%\sshd-task.xml'"

rem A one-off SYSTEM task does the rest, outside this session.
(
  echo schtasks /end /tn "sshd"
  echo schtasks /create /f /tn "sshd" /xml "%DATA%\sshd-task.xml"
  echo schtasks /run /tn "sshd"
  echo schtasks /delete /f /tn "sshd-fix"
) > "%DATA%\sshd-fix.bat"
schtasks /create /f /tn "sshd-fix" /sc once /st 00:00 /ru SYSTEM /tr "%DATA%\sshd-fix.bat" >nul 2>&1
schtasks /run /tn "sshd-fix"
echo Started. Connect again in 30 seconds and check:
echo   schtasks /query /tn sshd /xml ^| find "ExecutionTimeLimit"   (PT0S)
:end
