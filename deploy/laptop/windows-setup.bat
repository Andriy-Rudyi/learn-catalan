@echo off
rem The Windows side of the laptop server (deploy/laptop/): run once, as
rem administrator (right click, "Run as administrator").
rem
rem  * never sleep or hibernate on mains power, nothing on closing the lid;
rem  * the virtual machine "langsite" starts by itself, without a window,
rem    30 seconds after this user logs in.
rem
rem Logging in by itself after a restart is set in "netplwiz" (see README).

echo Power: no sleep, no hibernation, nothing on closing the lid...
powercfg -change -standby-timeout-ac 0
powercfg -change -hibernate-timeout-ac 0
powercfg -change -monitor-timeout-ac 5
powercfg -setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0
powercfg -setdcvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0
powercfg -setactive SCHEME_CURRENT

echo The virtual machine starts at log-in...
schtasks /create /f /tn "langsite VM" /sc onlogon /delay 0000:30 ^
  /tr "\"C:\Program Files\Oracle\VirtualBox\VBoxManage.exe\" startvm langsite --type headless"

echo.
echo Done. Check: schtasks /query /tn "langsite VM"
pause
