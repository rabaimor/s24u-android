#!/system/bin/sh
# Keeps SukiSU Nova's Superuser list true, until its own fix is in a release: https://github.com/SukiSU-Nova/SukiSU-Nova/pull/1104
# The manager, v3.0.0, never hears of a new app: it lacks QUERY_ALL_PACKAGES, so its list goes stale while its process lives.
# This closes it, once it is in the background, after an app came or went; its next start reads the list anew.
# It lives in /data/adb/service.d on the phone, started at each boot. To drop it: delete it there and restart.
A=com.sukisu.nova
[ "$1" = run ] || { setsid sh "$0" run >/dev/null 2>&1 </dev/null & exit 0; }
names() { cut -d' ' -f1 /data/system/packages.list | sort | cksum; }
old=$(names)
inotifyd - /data/system:y | while read -r e d f; do
  [ "$f" = packages.list ] || continue
  new=$(names); [ "$new" = "$old" ] && continue
  old=$new
  p=$(pidof $A) || continue
  # am kill leaves an app alone while it is in use
  while [ "$(pidof $A)" = "$p" ]; do am kill $A </dev/null; sleep 4; done
done
