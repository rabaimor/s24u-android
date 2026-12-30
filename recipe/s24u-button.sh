#!/system/bin/sh
# SIDE_BUTTON=yes. The side button pressed twice or held: your script, /data/adb/s24u/double.sh
# or hold.sh, or else the torch and play/pause. Run by init, from s24u-button.rc.
own=/data/adb/s24u/$1.sh
[ -f "$own" ] && exec /system/bin/sh "$own"
case $1 in
  double) l=/sys/class/camera/flash/rear_flash
          case $(cat $l) in 0|9) echo 1 >$l ;; *) echo 0 >$l ;; esac ;;   # off reads 0, or 9 before the first write; on reads another number
  hold) cmd media_session dispatch play-pause ;;
esac
