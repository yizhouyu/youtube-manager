#!/bin/bash
# Global upload lock: at most ONE upload (YouTube long / Shorts / captions, B站 biliup) runs at a time on this Mac.
# Usage: scripts/upload_lock.sh <command> [args...]      e.g. scripts/upload_lock.sh venv/bin/python -u .../upload_bili.py
#        scripts/upload_lock.sh --status                 print who holds the lock (exit 0 = free, 1 = held)
# Lock = atomic mkdir of $LOCK (macOS has no flock); $LOCK/pid, cmd, since describe the holder. A lock left by a
# dead process is cleared. While waiting it also refuses to start when an upload process is running OUTSIDE the
# lock (an old chain that does not use this script): pattern $UPLOAD_PAT, minus this lock's own process tree.
# Waiters queue first-come-first-served (ticket files in $WAITDIR). Exit code = the command's exit code.
LOCK=${UPLOAD_LOCK:-/tmp/yt-upload.lock}
WAITDIR=$LOCK.wait
LOG=/tmp/yt-upload-lock.log
UPLOAD_PAT='upload_long\.py|upload_shorts\.py|upload_bili\.py|upload_captions\.py|bin/biliup|biliup -u'

holder() { cat "$LOCK/pid" 2>/dev/null; }
if [ "$1" = "--status" ]; then
  p=$(holder)
  if [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then
    echo "held by pid $p since $(cat "$LOCK/since"): $(cat "$LOCK/cmd")"; exit 1; fi
  echo "free"; exit 0
fi
[ $# -gt 0 ] || { echo "usage: $0 <command> [args...] | --status" >&2; exit 2; }

ancestor_of() {  # ancestor_of <pid> <ancestor>: true when <ancestor> is <pid> or one of its parents
  local p=$1
  while [ -n "$p" ] && [ "$p" -gt 1 ]; do
    [ "$p" = "$2" ] && return 0
    p=$(ps -o ppid= -p "$p" 2>/dev/null | tr -d ' ')
  done
  return 1
}
foreign_upload() {  # an upload process not started through this lock (and not a waiter of it)
  local holder_pid; holder_pid=$(holder)
  ps axo pid=,command= | grep -E "$UPLOAD_PAT" | grep -v -E "grep|upload_lock\.sh|crashpad|Google Drive" |
  while read -r pid cmd; do
    [ -n "$holder_pid" ] && ancestor_of "$pid" "$holder_pid" && continue
    ancestor_of "$pid" $$ && continue
    echo "$pid $cmd"; break
  done
}

mkdir -p "$WAITDIR"
TICKET="$WAITDIR/$(date +%s).$$"
touch "$TICKET"
GOT=""
cleanup() { rm -f "$TICKET"; [ -n "$GOT" ] && [ "$(holder)" = "$$" ] && rm -rf "$LOCK"; }
trap cleanup EXIT
trap 'exit 143' INT TERM

first_in_line() {
  for f in $(ls "$WAITDIR" 2>/dev/null | sort -n); do
    pid=${f#*.}
    kill -0 "$pid" 2>/dev/null || { rm -f "$WAITDIR/$f"; continue; }
    [ "$pid" = "$$" ]; return
  done
  return 0
}
said=""
while true; do
  p=$(holder)
  if [ -d "$LOCK" ] && { [ -z "$p" ] || ! kill -0 "$p" 2>/dev/null; }; then
    # a holder that died without cleanup (allow a few seconds for a fresh mkdir to write its pid)
    [ -z "$p" ] && sleep 3 && p=$(holder)
    if [ -z "$p" ] || ! kill -0 "$p" 2>/dev/null; then
      echo "$(date '+%F %T') stale lock (pid ${p:-?}) cleared" >> "$LOG"; rm -rf "$LOCK"; fi
  fi
  if first_in_line && [ -z "$(foreign_upload)" ] && mkdir "$LOCK" 2>/dev/null; then
    echo $$ > "$LOCK/pid"; echo "$*" > "$LOCK/cmd"; date '+%F %T' > "$LOCK/since"
    GOT=1; break
  fi
  if [ -z "$said" ]; then
    why=$(foreign_upload); [ -n "$why" ] && why="unlocked upload running: $why" || why="lock: $(cat "$LOCK/cmd" 2>/dev/null)"
    echo "$(date '+%F %T') waiting for the upload lock ($why)" >&2; said=1
  fi
  sleep 20
done
rm -f "$TICKET"
echo "$(date '+%F %T') pid $$ START $*" >> "$LOG"
"$@" &
child=$!
trap 'kill -TERM $child 2>/dev/null; wait $child; exit 143' INT TERM
wait $child; rc=$?
echo "$(date '+%F %T') pid $$ END rc=$rc $*" >> "$LOG"
exit $rc
