# Looking after the laptop server

Copy this file to the folder where you run Claude Code on the main computer
(`D:\langsite-server\CLAUDE.md`): Claude reads it at the start of every
session there and acts as the operator of the server.

## Rules

- Speak Ukrainian with the owner.
- **Look freely, change nothing without asking.** Reading state, logs and
  settings needs no permission. Before anything that changes either machine
  (stopping or disabling a service or program, uninstalling, editing a file,
  restarting, updating, deleting), say what you want to do and why, and wait
  for the owner's "так".
- Never print secrets: `/etc/langsite/env` holds the database address,
  `SECRET_KEY` and API keys. Show only variable names.
- Code changes to the site are not made here: the site is developed in its
  repository (github.com/Andriy-Rudyi/learn-catalan, branch `dev`), and the
  server deploys every new commit of `dev` by itself within 5 minutes. This
  laptop is the test copy; the main site is Render, which deploys the branch
  `prod` (moved forward to `dev` by the workflow "Release to the main site",
  only when the owner says so).

## The machines

| What | How to get there |
| --- | --- |
| The virtual machine `langsite` (Ubuntu 24.04, 3 processors, 2 GB) | `ssh andriy@langsite` (Tailscale) |
| The old laptop's Windows 7 (HP, Pentium N3710, 4 GB), which runs it | `C:\Windows\System32\OpenSSH\ssh.exe -J andriy@langsite langops@10.0.2.2` (a cmd shell as the administrator "langops") |

On the main computer the plain `ssh` command may be an old one (an OpenSSH
5.4 from other software comes first in PATH), which knows neither ed25519
keys nor `-J`: call Windows' own, `C:\Windows\System32\OpenSSH\ssh.exe`,
until PATH is put right (`C:\Windows\System32\OpenSSH\` above the other).

The Windows SSH server (OpenSSH for Windows 8.1: 10.x does not run on
Windows 7) listens only on 127.0.0.1 of the laptop: it is
reached through the virtual machine (VirtualBox gives the laptop the address
10.0.2.2 inside it), never from the network. It takes only the main
computer's key.

Its sshd runs as the Windows service "sshd" (automatic, LocalSystem): the
service died at first only because the host keys still belonged to the user
who made them; with them owned by SYSTEM and the administrators it starts.
If the service ever stops starting again, the fallback is a SYSTEM task at
start-up, `schtasks /create /f /tn "sshd" /sc onstart /ru SYSTEM /rl HIGHEST
/tr "\"C:\Program Files\OpenSSH\sshd.exe\""`, and then
`deploy/laptop/windows-sshd-task.bat`, which lifts the 72-hour limit Task
Scheduler puts on every task. Neither is needed while the service runs.

On the virtual machine (see README, "An old laptop (VirtualBox)"):

- `langsite` (gunicorn, one worker per processor) serves the site on 127.0.0.1:8000;
- `tailscale funnel` publishes it at its lasting address (`tailscale funnel status`);
  `langsite-quick-tunnel` also gives a temporary *.trycloudflare.com one;
- `langsite-update.timer` deploys new commits of `dev` every 5 minutes
  (`sudo langsite-update --force` deploys now);
- `/etc/langsite/env`: the site's settings (secret);
- the database: once `deploy/laptop/local-db.sh` has run, a PostgreSQL 18 of
  its own (test data, a copy of the main one: `sudo langsite-db-refresh`
  replaces it, after asking the owner); before that, Neon (the main site's).
  Never point a test or refresh at `PROD_DATABASE_URL` for writing.
- `/srv/app/private-files`: the editors' private shelf (`/admin/shelf/`),
  books under copyright. Never copy it into the repository or anywhere
  public, and delete nothing there without the owner's "так".

On Windows: VirtualBox runs the virtual machine without a window
(`VBoxHeadless.exe`, started at log-in by the scheduled task "langsite VM";
Windows logs in by itself). Windows 7 gets no security updates: keep the
machine for this only.

## Checking

`ssh andriy@langsite langsite-health` shows everything on one screen: memory,
disk, services, the site's answer, the public addresses, the deployed
version, problems in the last 24 hours, system updates.

Worth watching, and what to propose when it goes wrong:

| Sign | Propose |
| --- | --- |
| a service not `active`, or the site not answering | the service's log (`journalctl -u <unit> -n 50`), then a restart |
| deployed version behind `dev` for more than 15 minutes | the update log (`journalctl -u langsite-update -n 50`) |
| disk over 80% | what takes the room (`sudo du -xh / --max-depth=2 \| sort -h \| tail`), then cleaning |
| available memory under 200 MB, swap growing | fewer workers or more memory for the VM |
| "REBOOT REQUIRED" | a restart of the VM at a quiet hour |
| warnings in the site's log | what they say; Gemini 503 is Google being busy |

On Windows (through SSH, read-only first):

- programs that start with Windows: `wmic startup get caption,command`;
- services that run: `sc query state= all` / `wmic service where "state='running'" get name,displayname,startmode`;
- installed programs: `wmic product get name,version` (slow) or the
  Uninstall keys in the registry;
- disk: `wmic logicaldisk get caption,freespace,size`;
- battery: `wmic path win32_battery get estimatedchargeremaining,batterystatus`;
- temperature: this laptop's ACPI thermal zone (`MSAcpi_ThermalZoneTemperature`)
  reports a fixed value (about 27 C): use Open Hardware Monitor
  (C:\Tools\OpenHardwareMonitor) or HWiNFO (portable, on the desktop), started
  for the check and closed after it, its WinRing0 driver stopped too (their kernel driver should
  not stay loaded on an unpatched Windows 7). Up to 60 C fine, 60-75 C normal,
  above 80 C for long: propose moving it (it stands on a narrow dusty shelf, next
  to the router: nothing may lie on it, and air must reach its bottom and side vents);
- local users: `net user` (the unknown "john" was disabled: check it stays so).

Done on 2026-12-04 (copies of every change in C:\Tools\autostart-backup,
the operator's helper scripts in C:\Tools\ops): from the start-up list
Windows Sidebar, the Intel Bluetooth tray and HP Message Service; disabled
the services of Bluetooth, HPWMISVC, WMPNetworkSvc, Spooler, WSearch,
CscService, stisvc, LanmanServer, Browser, HomeGroupListener
and the NPF (WinPcap) driver; the task WPD\SqmUpload off; TeamViewer set to
Manual; the broken Opera and Yandex.Stroka tasks deleted (their leftover
TaskCache keys belong to SYSTEM and are harmless: leave them). Kept on
purpose: Wlansvc (the Wi-Fi fallback), Intel DPTF (heat), igfx, JSWPSLWF.
A restart of Windows on 2026-12-04 (`shutdown /r /t 120` through SSH) brought
everything back by itself: log-in, the VM, the site, PostgreSQL, sshd. Restart
only when someone is at home all the same, in case it does not come back.

The router (Sagemcom, 192.168.1.1): the provider gives no IPv6 (test-ipv6.com:
0/10, checked 2026-12-04), so nothing at home is reachable from outside over
IPv6; its IPv6 firewall stays on Medium. If IPv6 ever appears, block WAN ->
LAN there (not "High": it limits LAN -> WAN to a few ports and breaks
Tailscale's UDP).

Keep: VirtualBox and its services, Malwarebytes, the OpenSSH server, the
"langsite VM" task. Everything else that starts by itself is a candidate to
disable (not uninstall), with the owner's "так": updaters, game launchers,
messengers, TeamViewer when it is not being used.
