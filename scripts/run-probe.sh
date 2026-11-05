#!/bin/zsh
# Run one Windows probe in an existing prefix with a time limit, then always stop that prefix's
# processes (wineserver -k, then anything still holding the prefix open).
#   run-probe.sh "<app>.app" <prefix> <seconds> <program.exe> [args...]
# Extra environment (GRAPHICS_BACKEND, WINEDLLOVERRIDES, ...) is passed through from the caller.
app=$1 prefix=$2 limit=$3; shift 3
wine="$app/Contents/MacOS/wine" server="$app/Contents/MacOS/wineserver"
out=$(mktemp)
start=$(date +%s)
WINEPREFIX=$prefix WINEDEBUG=${WINEDEBUG:--all} "$wine" "$@" > "$out" 2>&1 &
pid=$!
result=timeout
while (( $(date +%s) - start < limit )); do
  if ! kill -0 $pid 2>/dev/null; then wait $pid; result="exit $?"; break; fi
  sleep 1
done
WINEPREFIX=$prefix "$server" -k 2>/dev/null
sleep 1
for p in $(lsof -t +D "$prefix" 2>/dev/null | sort -u); do kill -9 $p 2>/dev/null; done
sleep 1
left=$(lsof -t +D "$prefix" 2>/dev/null | sort -u | wc -l | tr -d ' ')
echo "[$result after $(( $(date +%s) - start ))s, $left left running]"
cat "$out"; rm -f "$out"
