# AGENTS.md

Read before changing anything here.

## The rules

- **What could lock the phone is never risked.** [docs/lock.md](docs/lock.md) binds every script and every line in the documents. Nothing here writes a bootloader partition or `toolsfv`, but for `s24u-guard back`, which only puts back what the phone has just started from.
- **Every change to Google's image is a line in `recipe/`,** with its reason beside it. Nothing is edited by hand, and an image is never patched: it is built again.
- **The vendor half is never written.** What it needs different lies over it at the start, or is told not to run.
- **Nothing of Google's is removed** until use shows it is useless.
- **Nobody's files are in here:** not Samsung's, not Google's, not a serial number. The build takes what it needs out of the user's own downloads.
- **A choice that touches safety is the user's:** it stands in `config`, and the build stops while it is empty.
- **A check that can't run is a BAD,** never a silent skip. A known exception is written down with its reason, as in `recipe/loose-ends.txt`.
- **A claim says how it is known:** measured on the phone or on the files, read in a source, reported by others, or inferred.
- **No path, host or name of anyone's setup** outside `config`, which git doesn't track.
- **[docs/from-new.md](docs/from-new.md) stays true:** it is the whole way from a new phone to this state. A change to any step, here, in the unlock guide or in `s24u-orangefox`, is held against it in the same go.
- **Small files,** each opening with what it is for.

## A new image of Google's

1. `./build <zip>`.
2. A BAD names what no longer fits. Read Google's side first, then change the recipe, never the check.
3. When it is finished: the date and the build in the README's "Where it stands", and what is new in `docs/how.md`.

## A new SukiSU Nova

1. `root/build`: the tag, its commit, the version and the checksum of the new `ksud`, all in its first lines.
2. `root/samsung.patch` no longer applies: fit it by hand in the `source` folder `root/build` leaves, and write it anew from there with `git diff`. Its two rules: nothing writes into the kernel's own tables or code, and credentials go through Samsung's own functions.
3. Every new module is loaded in a recovery first, `/data` unmounted, with `ksud insmod kernelsu.ko early=1`: a crash there costs one restart. Then by hand into the running phone, then an image.

## A change that was made on the running phone

It is lost with the next image unless it is in the recipe.
`./compare` lists what differs between the phone and the finished folder; each line goes into `recipe/` or is dropped on purpose.

## Trying it

- `./build` twice with the same files gives the same checksum of `system.img`.
- `sh place.sh look` and `write` run on a plain file with `S=<copy>`.
- `lib/ext4.py` and `lib/lp.py` run by themselves; their first lines say how.
