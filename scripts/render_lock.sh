#!/bin/bash
# Run a heavy job (render / bake / Demucs / whisper) only when the machine has room for it.
# Usage: [PRIO=1|2|3] [MAX_SLOTS=2] scripts/render_lock.sh <command> [args...]
# Slot 1 is free whenever no heavy job runs. Further slots (up to MAX_SLOTS, default 2) open only
# while the Mac has headroom: memory free >= MIN_FREE % (memory_pressure), swap used <= MAX_SWAP_MB,
# and 1-minute load < MAX_LOAD. Otherwise the job waits and re-checks every 15 s.
# A job in slot 2+ is paused (SIGSTOP) while memory free < 15 % or swap > 9 GB, and resumed at >= 30 %.
# Disk: a job starts only with enough free space on the volume of /tmp (render caches) and ~/Desktop: a --final
# render needs >= 60 GB, any other render >= 20 GB, other heavy jobs >= 10 GB (MIN_DISK_GB overrides). Short of it
# the job waits, re-checks every minute and logs why (12/06: the disk filled to 3 GB and killed 133's final).
# PRIO 1 = most important (default 2). A waiting job never takes a slot while a more important
# job is waiting. Slot = atomic mkdir; a slot or wait marker left by a dead process is cleared.
LOCK=/tmp/yt-heavy-job.lock   # slot 1 (scripts/status.py reads it); slot n>1 is $LOCK.n
WAITDIR=/tmp/yt-heavy-job.wait
LOG=/tmp/yt-heavy-job.log
PRIO=${PRIO:-2}
MAX_SLOTS=${MAX_SLOTS:-2}
MIN_FREE=${MIN_FREE:-35}
MAX_SWAP_MB=${MAX_SWAP_MB:-6000}
MAX_LOAD=${MAX_LOAD:-$(( $(sysctl -n hw.ncpu) * 8 / 10 ))}
case " $* " in
  *" --final "*) NEED_GB=${MIN_DISK_GB:-60} ;;
  *src.editor.render*|*render.py*) NEED_GB=${MIN_DISK_GB:-20} ;;
  *) NEED_GB=${MIN_DISK_GB:-10} ;;
esac
disk_free_gb() { df -g /tmp | awk 'NR==2 {print $4}'; }
mkdir -p "$WAITDIR"
ME="$WAITDIR/$PRIO.$$"
touch "$ME"
SLOT=""
cleanup() { rm -f "$ME"; [ -n "$SLOT" ] && [ "$(cat "$SLOT/pid" 2>/dev/null)" = "$$" ] && rm -rf "$SLOT"; }
trap cleanup EXIT
trap 'exit 143' INT TERM
slot_dir() { [ "$1" = 1 ] && echo "$LOCK" || echo "$LOCK.$1"; }
higher_waiting() {
  for f in "$WAITDIR"/*; do
    [ -e "$f" ] || continue
    b=$(basename "$f"); p=${b%%.*}; pid=${b#*.}
    kill -0 "$pid" 2>/dev/null || { rm -f "$f"; continue; }
    [ "$p" -lt "$PRIO" ] && return 0
  done
  return 1
}
running() {  # count live slots, clearing dead ones
  n=0
  for i in $(seq 1 "$MAX_SLOTS"); do
    d=$(slot_dir "$i")
    [ -d "$d" ] || continue
    pid=$(cat "$d/pid" 2>/dev/null)
    if [ -n "$pid" ] && ! kill -0 "$pid" 2>/dev/null; then rm -rf "$d"; continue; fi
    n=$((n + 1))
  done
  echo "$n"
}
headroom() {  # sets WHY; true when another heavy job fits
  free=$(memory_pressure -Q 2>/dev/null | awk -F': ' '/free percentage/ {print $2+0}')
  swap=$(sysctl -n vm.swapusage | awk '{for (i=1;i<=NF;i++) if ($i=="used") {v=$(i+2); sub(/M/,"",v); print int(v)}}')
  load=$(sysctl -n vm.loadavg | awk '{print int($2)}')
  WHY="free=${free:-?}% swap=${swap:-?}M load=${load:-?}"
  [ -n "$free" ] && [ "$free" -ge "$MIN_FREE" ] && [ "${swap:-0}" -le "$MAX_SWAP_MB" ] && [ "${load:-0}" -lt "$MAX_LOAD" ]
}
said=""; dsaid=0
while :; do
  dfree=$(disk_free_gb)
  if [ -n "$dfree" ] && [ "$dfree" -lt "$NEED_GB" ]; then   # not enough disk: wait, check again in a minute
    now=$(date +%s)
    if [ $((now - dsaid)) -ge 600 ]; then   # log on the first wait, then every 10 minutes
      echo "$(date '+%m-%d %H:%M') wait (disk: ${dfree} GB free, needs ${NEED_GB} GB) $*" >> "$LOG"; dsaid=$now
    fi
    sleep 60 & wait $!; continue   # interruptible: a TERM reaches the trap at once
  fi
  if ! higher_waiting; then
    n=$(running)
    if [ "$n" -eq 0 ] || { [ "$n" -lt "$MAX_SLOTS" ] && headroom; }; then
      for i in $(seq 1 "$MAX_SLOTS"); do
        d=$(slot_dir "$i")
        if mkdir "$d" 2>/dev/null; then SLOT=$d; break; fi
      done
      [ -n "$SLOT" ] && break
    elif [ -z "$said" ] && [ "$n" -lt "$MAX_SLOTS" ]; then
      echo "$(date '+%m-%d %H:%M') wait (no headroom: $WHY) $*" >> "$LOG"; said=1
    fi
  fi
  sleep 15
done
echo $$ > "$SLOT/pid"; echo "P$PRIO $*" > "$SLOT/cmd"; rm -f "$ME"
headroom; echo "$(date '+%m-%d %H:%M') start $(basename "$SLOT") ($WHY disk=$(disk_free_gb)G) $*" >> "$LOG"
# Run the job in its own process group, so the whole job (python → ffmpeg) can be paused or stopped together.
perl -e 'setpgrp(0, 0); exec { $ARGV[0] } @ARGV or exit 127' "$@" &  # block form: never via sh, even for one arg with spaces
JOB=$!
trap 'kill -CONT -- "-$JOB" 2>/dev/null; kill -TERM -- "-$JOB" 2>/dev/null; exit 143' INT TERM
paused=""
while kill -0 "$JOB" 2>/dev/null; do
  sleep 10 & wait $!  # interruptible, so a TERM reaches the trap at once
  [ "$SLOT" = "$LOCK" ] && continue  # slot 1 is never paused
  headroom
  if [ -z "$paused" ] && { [ "${free:-100}" -lt 15 ] || [ "${swap:-0}" -gt 9000 ]; }; then
    kill -STOP -- "-$JOB" 2>/dev/null && paused=1 && echo "$(date '+%m-%d %H:%M') pause $(basename "$SLOT") ($WHY) $*" >> "$LOG"
  elif [ -n "$paused" ] && [ "${free:-0}" -ge 30 ] && [ "${swap:-0}" -le 9000 ]; then
    kill -CONT -- "-$JOB" 2>/dev/null; paused=""; echo "$(date '+%m-%d %H:%M') resume $(basename "$SLOT") ($WHY)" >> "$LOG"
  fi
done
wait "$JOB"
