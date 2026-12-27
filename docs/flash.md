# Onto the phone, and back

The plan for the first flash.
Every step was read or rehearsed on files; none has run on a phone yet, and what each one shows is written here once it has.

Read [lock.md](lock.md) first.
**The data goes:** the phone is formatted once, so save what you want to keep.

## Before

- The phone runs the very Samsung build the folder was made with: `getprop ro.build.version.incremental` names it, and the folder's name ends in it.
- The recovery starts, offers fastbootd or a root shell, and its "Format Data" makes `/data` a plain f2fs with casefolding, project quotas and compression, which Samsung's vendor half counts on.
  It empties `/metadata` as well, where One UI keeps notes of its own that Android 18 would read; Samsung's own reset does that too (read, Android's `wipe_data.cpp`).
- The battery is over 60 %.
- The folder's checksums hold:

```sh
sha256sum -c SHA256
```

## 1. The check of the system goes off

`vbmeta` holds the checksums the phone tests its system against, on an unlocked phone too.
`vbmeta-off.img` is Samsung's own with one byte changed: the flags that say "don't test".
In fastbootd:

```sh
fastboot flash vbmeta vbmeta-off.img
```

## 2. The new system

In fastbootd, `system`, `product` and `system_ext` leave the table of `super`, and the new `system` takes their room.
Its size is the one of `system.img`:

```sh
fastboot delete-logical-partition product
fastboot delete-logical-partition system_ext
fastboot delete-logical-partition system
fastboot create-logical-partition system $(stat -c %s system.img)
fastboot flash system system.img
```

If fastbootd doesn't come up: `system.img`, `table.bin` and `place.sh` onto the phone, and in the recovery's root shell

```sh
sh place.sh look
```

which only reads, then

```sh
sh place.sh write
```

It stops at any checksum that is not the rehearsed one.
Stopped halfway, it is run again: the table goes in last.

## 3. The data

"Format Data" in the recovery, which erases everything.
Then see that `/metadata` is empty too:

```sh
adb shell ls -A /metadata
```

If it isn't, this empties it:

```sh
adb shell 'rm -r /metadata/*'
```

## 4. The first start

It can take several minutes.
With adb open in the config, the computer gets a shell long before the screen is ready.
Within its first minutes, while the log still reaches back to the start:

```sh
./look
```

It only reads, marks what is not as it should be, and keeps the whole log beside its answers.
These matter first:

| Line | Right is |
|---|---|
| nothing on /data is encrypted | `unsupported` |
| Samsung's recovery was not put back | `no word of it since the start` |
| the codec service | `running` |
| the screen | whether 450 dpi fits the size |
| the SIM | `LOADED` |

The proof for the recovery is the next step, which goes through it: yours comes up, not Samsung's.

## 5. Root, after a start without it

So a start that fails says which of the two it was:

```sh
fastboot flash init_boot init_boot-root.img
```

Then the manager app from the same SukiSU Nova release.
`init_boot-samsung.img` is the way back from it.

The guard of the bootloader's partitions starts with the root ([lock.md](lock.md)).
See that it does, now and after every new image or root release:

```sh
adb shell su -c s24u-guard
```

| Line | Right is |
|---|---|
| `toolsfv` | `as at this start` |
| `writable` | `none of the 31 partitions of the bootloader` |
| `watched` | `yes` |

## If it doesn't start

The recovery and Download mode don't need the system, so there is always a way in (inferred).

| What you see | What it likely is | What to do |
|---|---|---|
| Android's animation for over ten minutes | a service hangs, while adb already answers | save `adb logcat -b all -d` and `adb shell getprop`, then `adb reboot recovery` |
| Restarts by itself, over and over | the kernel or a main service breaks off | the keys into the recovery, and save `/proc/last_kmsg` and `/sys/fs/pstore` there, as far as they exist |
| Download mode by itself | `init` gave up before anything ran, as when the SELinux rules don't fit; its last resort is the bootloader (read, `reboot_utils.cpp`) | the same |

The keys, with the cable in a computer: hold Volume down and the side button until the screen goes black, then at once Volume up and the side button, until the recovery comes.
In Download mode's warning screen, never hold Volume up: [lock.md](lock.md).

## The way back to One UI

Samsung's `super.img.lz4`, from the firmware's AP package, and `vbmeta.img.lz4`, from its BL package, alone in a tar of their own, through Download mode; then the data is formatted again.
**Those two files alone.**
Never the BL package itself: its bootloader would lock and erase the phone.
