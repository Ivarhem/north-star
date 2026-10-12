#!/usr/bin/env bash
# Polestar L0/L1 타이머 해제. 루프 폴더와 원장은 건드리지 않는다.
set -euo pipefail
dst="$HOME/.config/systemd/user"
for u in polestar-L1-pt-observe polestar-L0-weekly-review; do
  systemctl --user disable --now "$u.timer" 2>/dev/null || true
  rm -f "$dst/$u.service" "$dst/$u.timer"
done
systemctl --user daemon-reload
systemctl --user list-timers --all --no-pager 'polestar-*' || true
