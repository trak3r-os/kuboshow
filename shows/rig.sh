# Sourced by the scripts of this folder: the machines of your rig. The values come from rig.env, next to this file
# (copy rig.env.example); that file is not in git. A variable already set in the environment wins.
_rig=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/rig.env
if [ -f "$_rig" ]; then _keep=$(export -p); . "$_rig"; eval "$_keep"; fi
PI_HOST=${PI_HOST:-pi@kshow.local}; KUBOSHOW=${KUBOSHOW:-http://${PI_HOST#*@}:8090}
SSH_COMMON="-o BatchMode=yes -o ConnectTimeout=8"
P="${PI_KEY:+-o IdentitiesOnly=yes -i $PI_KEY }$SSH_COMMON"                 # ssh and scp options, the Pi
R=$PI_HOST
O="${AMIGA_KEY:+-o IdentitiesOnly=yes -i $AMIGA_KEY }${AMIGA_KNOWN_HOSTS:+-o UserKnownHostsFile=$AMIGA_KNOWN_HOSTS }$SSH_COMMON"
A=${AMIGA_HOST:-}                                                           # the Amiga
[[ ${A#*@} =~ ^[0-9.]+$ ]] && AMIGA_IP=${AMIGA_IP:-${A#*@}}                    # only this address may use the Amiga's part of Amiga Live
need() { local v; for v; do [ -n "${!v}" ] || { echo "set $v in shows/rig.env (see rig.env.example)" >&2; exit 1; }; done; }
