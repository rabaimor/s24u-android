#!/system/bin/sh
# Android maps system read-only at every start, though the table of super lets it be written.
# SYSTEM_RW=yes. Run once by init, a line of s24u-root.rc: the same map is loaded again
# without the flag, so that "mount -o remount,rw /" works from then on. / itself stays
# mounted read-only until asked. No journal goes on system: one that a crash leaves open
# can't be replayed on the read-only map, and then system doesn't mount (measured).
say() { echo "s24u-system-rw: $*" >/dev/kmsg; setprop s24u.system_rw "$1"; }
dev=/dev/block/mapper/system
was=$(dmctl info system | grep -o 'r[ow] *$' | tr -d ' ')
[ "$was" = rw ] && { say "writable already"; exit; }
table=$(dmctl table system | tail -n +2)
args=
end=0
while read -r range kind to sector; do
  start=${range%-*}; stop=${range#*-}; stop=${stop%:}
  [ "$kind" = linear, ] && [ "$start" = "$end" ] || { say "refused, unexpected map: $range $kind"; exit 1; }
  args="$args linear $start $((stop - start)) $to $sector"
  end=$stop
done <<EOT
$table
EOT
[ "$end" = "$(blockdev --getsz $dev)" ] || { say "refused, the map ends at $end"; exit 1; }
dmctl replace system $args && blockdev --setrw $dev && say "lifted, was $was" || say "failed, was $was"
