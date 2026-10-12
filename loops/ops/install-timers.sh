#!/usr/bin/env bash
# Polestar L0/L1 타이머 등록 (systemd --user). 회차 뒤에 bin/polestar-publish 가 게시 경로만 커밋해 미러로 push 한다. 사용자 직접 지시가 있을 때만 실행한다.
# 원복: bash rollback-timers.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
dst="$HOME/.config/systemd/user"
units=(polestar-L1-pt-observe polestar-L0-weekly-review)
mkdir -p "$dst"
for u in "${units[@]}"; do
  install -m 0644 "$here/$u.service" "$here/$u.timer" "$dst/"
done
systemctl --user daemon-reload
for u in "${units[@]}"; do
  systemd-analyze --user verify "$dst/$u.service" "$dst/$u.timer"
  systemctl --user enable --now "$u.timer"
done
systemctl --user list-timers --all --no-pager 'polestar-*'
