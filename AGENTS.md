# Raspberry Pi Project

This project manages a Raspberry Pi 5 running Raspberry Pi OS Lite (Trixie, arm64)
remotely over SSH from this laptop. opencode runs locally on the laptop and acts on
the Pi by running commands through SSH.

## Target device

- SSH alias: `pi` (configured in `~/.ssh/config`)
- Address: `192.168.10.76` (Ethernet) / `192.168.10.77` (Wi-Fi); `~/.ssh/config` currently uses the Wi-Fi one. The IP may change
- User: `iptv`
- Hostname on device: `iptv1`
- Auth: key-based, passwordless (laptop's `~/.ssh/id_ed25519`)
- Sudo: passwordless (`/etc/sudoers.d/010_iptv-nopasswd`)

## How to run commands on the Pi

Always operate on the Pi by prefixing commands with `ssh pi`:

```bash
ssh pi 'hostname'
ssh pi 'sudo systemctl status ssh'
ssh pi 'cat /etc/os-release'
```

Sudo works non-interactively:

```bash
ssh pi 'sudo apt update'
ssh pi 'sudo systemctl restart <service>'
```

## Editing files on the Pi

Two options:

1. One-off edits via SSH (small changes):
   ```bash
   ssh pi 'sudo tee /etc/some/file > /dev/null <<EOF
   ...content...
   EOF'
   ```

2. Optional SSHFS mount for direct Read/Edit/Write with local tools:
   ```bash
   sudo apt install -y sshfs        # laptop, once
   mkdir -p ~/Documents/Projects/IPTV/mnt
   sshfs pi:/home/iptv ~/Documents/Projects/IPTV/mnt
   # unmount with: fusermount -u ~/Documents/Projects/IPTV/mnt
   ```

## Notes

- If the IP changes, update `HostName` in `~/.ssh/config` under `Host pi`.
- Verify connectivity with: `ssh pi 'echo ok'`

## Git workflow (always)

- Repository: `git@github.com:easyiptvbox/easyiptvbox.git` (private), branch `main`.
- After every completed change: commit it and get it onto `main` on GitHub
  (`git add -A && git commit -m "..." && git push`). If work was done on
  another branch, merge it into `main` and push.
- Commit author for this repo: `easyiptvbox <easyiptvbox@proton.me>`.
- Keep `WHATS_NEW.md` current: add user-visible changes/fixes under the current
  week (newest week on top, keep only the last 10 weeks).
- The Pi updates itself on Mondays or via the app (Settings > Software updates).
  Pushing changes to the Pi directly is allowed when it helps testing:
  say what was copied/restarted, remove temporary files afterwards, and avoid
  restarting the TV service while someone is watching unless needed. Anything
  tested on the Pi must also be committed and pushed to `main`, so the next
  update does not undo it. Never touch `config.yaml`, profiles, watch history
  or secrets on the Pi except for a change the owner asked for.
- Never commit secrets or device data (provider credentials, `app/cache/`,
  `app/remotes.json`, real `config.yaml`); `.gitignore` covers these.
