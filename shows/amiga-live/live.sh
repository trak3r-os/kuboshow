#!/bin/bash
# live.sh start | stop | status | pi     Amiga Live: phones write to the real Amiga and choose what it plays.
#   start [ONCE]  starts the server on the Pi (phones: http://GUESTS:8091/), closes DemoConfig on the Amiga, copies the
#                 programs and demos to its memory (about 2 minutes the first time), loads the show "Amiga Live" on
#                 the wall and starts the jukebox. ONCE: one pass of the list instead of for ever.
#   stop          the jukebox ends after the program that is running now; the server on the Pi stops
#   status        what the Amiga has done and what the server says
#   pi            only the server and the show on the Pi (no Amiga)
# Everything on the Amiga goes to its memory: a reset or a power cut removes it; nothing is written to its disk. On the
# Pi it lives in ~/amiga-live. Needs: build.sh run here once, and the show "Amiga Arcade" already on the Pi.
# Addresses and keys: ../rig.env (see ../rig.env.example).
H=$(dirname "$(readlink -f "$0")"); ARCADE=$H/../amiga-arcade; ATTRACT=$H/../amiga-attract
. "$H/../rig.sh"
PI=$KUBOSHOW; GUESTS=${GUESTS:-${PI_HOST#*@}}; REMOTE=$AMIGA_SEES_PI; DEMOS=$AMIGA_DEMOS; PORT=8091
am() { timeout "${T:-20}" ssh $O $A "$1"; }
post() { curl -s -m 40 -o /dev/null -w '%{http_code}\n' -H 'Content-Type: application/json' -d "$2" "$PI$1"; }

pi_up() {
  echo "copying the server to the Pi"
  tar cf - -C "$H" --exclude=__pycache__ remote.py scenes.py badwords.txt jukebox.list web shaders |
    timeout 60 ssh $P $R 'mkdir -p ~/amiga-live && tar xf - -C ~/amiga-live' || exit 1
  # a server already running keeps its messages; "live.sh stop" first to start it anew
  timeout 40 ssh $P $R "cd ~/amiga-live || exit 1
    if [ -f remote.pid ] && grep -qa remote.py /proc/\$(cat remote.pid)/cmdline 2>/dev/null; then echo 'the server is running already'
    else nohup python3 remote.py --port $PORT --address $GUESTS ${AMIGA_IP:+--amiga $AMIGA_IP }--qr >remote.log 2>&1 </dev/null & echo \$! >remote.pid; sleep 2; fi
    cat remote.log; python3 scenes.py" || exit 1
}
pi_down() {
  timeout 20 ssh $P $R 'cd ~/amiga-live 2>/dev/null && [ -f remote.pid ] || exit 0
    grep -qa remote.py /proc/$(cat remote.pid)/cmdline 2>/dev/null && kill $(cat remote.pid); rm -f remote.pid'
}

case $1 in
pi) pi_up; post /api/project '{"action":"load","name":"Amiga Live"}';;
start)
  need AMIGA_HOST AMIGA_SEES_PI AMIGA_DEMOS
  for f in Jukebox Wall Drag nativo; do [ -f "$H/bin/$f" ] || { echo "run $H/build.sh first"; exit 1; }; done
  st=$(am status) || { echo "The Amiga does not answer (in a game, or off)."; exit 1; }
  grep -qE 'Attract|Jukebox' <<<"$st" && { echo "A list is running already (amiga-attract/arcade.sh stop, or live.sh stop)."; exit 1; }
  pi_up
  if grep -q DemoConfig <<<"$st"; then need DEMOCONFIG; (cd "$DEMOCONFIG" && timeout 25 python3 demo.py stop); sleep 3; fi
  n=$(sed -n 's/^Process *\([0-9]*\):.*RAM:Hands.*/\1/p' <<<"$st" | head -1); [ -n "$n" ] && { am "break $n C"; sleep 1; }
  scp -q $O "$H"/bin/{Jukebox,Wall,Drag,nativo} "$H"/jukebox.list "$ATTRACT"/bin/{Hands,Kubo,Probe} "$ATTRACT"/talk.hands $A:RAM: || exit 1
  am 'makedir RAM:D' >/dev/null 2>&1
  have=$(am 'list RAM:D DIRS LFORMAT "%N"')
  for d in $(grep -o '^[^#].*RAM:D/[A-Za-z]*' "$H/jukebox.list" | sed 's#.*RAM:D/##' | sort -u); do
    grep -qx "$d" <<<"$have" || { echo "copying $d"; timeout 180 scp -q -r $O "$DEMOS/$d" $A:RAM:D/ || exit 1; }
  done
  post /api/project '{"action":"load","name":"Amiga Live"}'
  am "delete RAM:Attract.log RAM:Attract.state RAM:Attract.bad RAM:Wall.log RAM:T/Attract.stop T:Attract.stop QUIET
Run >NIL: <NIL: RAM:Hands WATCH
Run >NIL: <NIL: RAM:Jukebox RAM:jukebox.list $2 DELAY 1 WATCHDOG GRACE 60 ALERTREBOOT NATIVO RAM:nativo HOOK \"RAM:Kubo $REMOTE\" REMOTE $REMOTE $PORT" >/dev/null 2>&1
  echo "started. Phones: http://$GUESTS:$PORT/   The host page is printed above.";;
stop)
  am 'echo >T:Attract.stop stop' && echo "The Amiga stops after the program that is running now." ||
    echo "The Amiga does not answer (in a game): run stop again in a moment."
  pi_down && echo "server stopped";;
status)
  am 'type RAM:Attract.log' || echo "No answer: a game has the machine, or it is restarting."
  timeout 20 ssh $P $R 'cat ~/amiga-live/remote.log' ;;
*) sed -n 2,10p "$0";;
esac
