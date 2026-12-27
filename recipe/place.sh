#!/bin/sh
# The new system into "super" by hand, from a recovery's root shell: the way
# for when fastbootd doesn't come up. It writes system's pieces, then the new
# table, and never touches Samsung's other parts. The build filled in the
# numbers below and ran this very script on a copy, the result read back whole.
#   sh place.sh look     only reads: the size, the table, Samsung's parts
#   sh place.sh write    look, then the pieces, the table, and look again
# D is the folder with system.img and table.bin, S the partition, W a folder
# for a copy of Samsung's old table; set them to try it on a file.
D=${D:-$(dirname "$0")}; S=${S:-/dev/block/by-name/super}; W=${W:-$D}
SIZE=@SIZE@
TABLE_OLD=@TABLE_OLD@
TABLE_NEW=@TABLE_NEW@
IMAGE=@IMAGE@
# system's pieces in MiB: where in the image, where in super, how many
PIECES='@PIECES@'
# Samsung's other parts, all of the room between the pieces
KEEP='@KEEP@'
sum() { sha256sum | cut -d' ' -f1; }
part() { dd if="$1" bs=1048576 skip="$2" count="$3" 2>/dev/null | sum; }
die() { echo "STOP: $*"; exit 1; }
case $1 in look|write) ;; *) die "say look or write" ;; esac
[ -e "$S" ] || die "no $S"
if [ -b "$S" ]; then n=$(blockdev --getsize64 "$S"); else n=$(stat -c %s "$S"); fi
[ "$n" = $SIZE ] || die "super is $n bytes, not $SIZE"
t=$(part "$S" 0 1)
case $t in
  $TABLE_OLD) echo "table: Samsung's" ;;
  $TABLE_NEW) echo "table: the new one" ;;
  *) die "a table neither Samsung's nor the new one: $t" ;;
esac
look() { echo "$KEEP" | while read -r a c; do echo "$a+$c $(part "$S" "$a" "$c")"; done; }
b=$(look) || exit 1
echo "Samsung's parts:"; echo "$b"
[ "$1" = write ] || exit 0
[ "$(part "$D/table.bin" 0 1)" = $TABLE_NEW ] || die "table.bin is not the rehearsed one"
echo "system.img: checking its sum"; [ "$(sum < "$D/system.img")" = $IMAGE ] || die "system.img is not the finished one"
if [ "$t" = $TABLE_OLD ]; then
  dd if="$S" of="$W/table-samsung.bin" bs=1048576 count=1 2>/dev/null && [ "$(part "$W/table-samsung.bin" 0 1)" = $TABLE_OLD ] || die "Samsung's table could not be saved"
fi
echo "$PIECES" | while read -r from to c; do
  echo "piece: $c MiB to $to"
  dd if="$D/system.img" of="$S" bs=1048576 skip="$from" seek="$to" count="$c" conv=notrunc,fsync 2>/dev/null || die "a piece was not written"
done || exit 1
echo "$PIECES" | while read -r from to c; do
  [ "$(part "$D/system.img" "$from" "$c")" = "$(part "$S" "$to" "$c")" ] || die "the piece at $to reads back different"
done || exit 1
echo "every piece reads back the same"
dd if="$D/table.bin" of="$S" bs=1048576 count=1 conv=notrunc,fsync 2>/dev/null || die "the table was not written"
[ "$(part "$S" 0 1)" = $TABLE_NEW ] || die "the table reads back different"
[ "$(look)" = "$b" ] || die "Samsung's parts changed"
echo "DONE: the new table and system are in, Samsung's other parts as before"
