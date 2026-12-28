#!/bin/bash
# arcade.sh start | stop | status     Amiga Arcade: the real Amiga runs its list and changes the scenes of KuboShow.
# Everything goes to the Amiga's memory: a reset or a power cut removes it. Nothing is written to its disk.
#   start [ONCE]   closes DemoConfig, copies the programs and demos (about 2 minutes the first time), opens the show
#                  "Amiga Arcade" on the wall and starts the list. ONCE: one pass instead of for ever.
#   stop           ends after the program that is running now
H=$(dirname "$(readlink -f "$0")"); . "$H/../rig.sh"; PI=$KUBOSHOW; HOOK=$AMIGA_SEES_PI; DEMOS=$AMIGA_DEMOS
am() { timeout "${T:-20}" ssh $O $A "$1"; }
post() { curl -s -m 40 -o /dev/null -w '%{http_code}\n' -H 'Content-Type: application/json' -d "$2" "$PI$1"; }
[ -n "$1" ] && need AMIGA_HOST
case $1 in
start)
  need AMIGA_HOST AMIGA_SEES_PI AMIGA_DEMOS
  st=$(am status) || { echo "The Amiga does not answer (in a game, or off)."; exit 1; }
  grep -q Attract <<<"$st" && { echo "It is running already."; exit 1; }
  if grep -q DemoConfig <<<"$st"; then need DEMOCONFIG; (cd "$DEMOCONFIG" && timeout 25 python3 demo.py stop); sleep 3; fi
  n=$(sed -n 's/^Process *\([0-9]*\):.*RAM:Hands.*/\1/p' <<<"$st" | head -1); [ -n "$n" ] && { am "break $n C"; sleep 1; }
  scp -q $O "$H"/bin/{Attract,Hands,Kubo,Probe,nativo} "$H"/{arcade.list,talk.hands} $A:RAM: || exit 1
  am 'makedir RAM:D' >/dev/null 2>&1
  have=$(am 'list RAM:D DIRS LFORMAT "%N"')
  for d in $(grep -o '^[^#].*RAM:D/[A-Za-z]*' "$H/arcade.list" | sed 's#.*RAM:D/##' | sort -u); do
    grep -qx "$d" <<<"$have" || { echo "copying $d"; timeout 180 scp -q -r $O "$DEMOS/$d" $A:RAM:D/ || exit 1; }
  done
  post /api/project '{"action":"load","name":"Amiga Arcade"}'
  am "delete RAM:Attract.log RAM:Attract.state RAM:Attract.bad RAM:T/Attract.stop T:Attract.stop QUIET
Run >NIL: <NIL: RAM:Hands WATCH
Run >NIL: <NIL: RAM:Attract RAM:arcade.list $2 DELAY 1 WATCHDOG GRACE 60 ALERTREBOOT NATIVO RAM:nativo HOOK \"RAM:Kubo $HOOK\"" >/dev/null 2>&1
  echo started;;
stop) am 'echo >T:Attract.stop stop' && echo "It stops after the program that is running now.";;
status) am 'type RAM:Attract.log' || echo "No answer: a game has the machine, or it is restarting.";;
*) sed -n 2,6p "$0";;
esac
