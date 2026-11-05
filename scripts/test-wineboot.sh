#!/bin/zsh
# Create a fresh prefix with an app's Wine, with a time limit, and always clean up after it.
#   test-wineboot.sh "<app>.app" <prefix> [seconds]
# Cleanup stops the prefix's wineserver, then kills any process that still has the prefix open
# (Windows processes show as C:\windows\..., so they can't be found by the app's path).
app=$1 prefix=$2 limit=${3:-120}
wine="$app/Contents/MacOS/wine" server="$app/Contents/MacOS/wineserver"
cleanup() {
  WINEPREFIX=$prefix "$server" -k 2>/dev/null
  sleep 1
  for pid in $(lsof -t +D "$prefix" 2>/dev/null | sort -u); do kill -9 $pid 2>/dev/null; done
  sleep 1
  left=$(lsof -t +D "$prefix" 2>/dev/null | sort -u | wc -l | tr -d ' ')
  echo "cleanup: $left processes left with the prefix open"
}
rm -rf "$prefix"; mkdir -p "${prefix:h}"
log="$prefix.log"
start=$(date +%s)
WINEPREFIX=$prefix WINEDEBUG=err+all,fixme-all "$wine" wineboot -u > "$log" 2>&1 &
launcher=$!
result=timeout
while (( $(date +%s) - start < limit )); do
  if ! kill -0 $launcher 2>/dev/null; then
    # wineboot returned; wait for the prefix's server to finish its work too
    if WINEPREFIX=$prefix perl -e 'alarm 30; exec @ARGV' "$server" -w 2>/dev/null; then result=ok; fi
    break
  fi
  sleep 1
done
echo "wineboot: $result after $(( $(date +%s) - start ))s; syswow64 $(ls "$prefix/drive_c/windows/syswow64" 2>/dev/null | wc -l | tr -d ' ') files, system32 $(ls "$prefix/drive_c/windows/system32" 2>/dev/null | wc -l | tr -d ' ') files"
[[ $result == ok ]] || ps -axo pid,%cpu,command | grep -iE 'C:\\windows' | grep -v grep | cut -c1-140
cleanup
