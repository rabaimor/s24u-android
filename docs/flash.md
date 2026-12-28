# Onto the phone, and back

The way that worked on an SM-S928B on 2026-12-27, from One UI on S928BXXS6DZG1 to a finished start of Android 18 Beta 2.
What was only read or rehearsed on files says so.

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

## The short way, from the recovery's own menu

For a recovery that can flash an image onto Super, as OrangeFox and TWRP can (done, with OrangeFox).
The build makes both files:

1. `vbmeta-off.img` and `super-menu.img` onto the phone, into `/tmp`: they go into the phone's memory, 2 GB.
   Hold their checksums against `SHA256` there, before anything is flashed.
2. Flash `vbmeta-off.img` onto VBMeta.
3. Flash `super-menu.img` onto Super.
   It writes the new table and `system` alone; Samsung's parts in `super` stay as they are.
4. The first time only: section 3, then restart into the system.

A later image needs step 3 alone, and nothing on `/data` is lost (inferred).
Between the steps, never restart into the system: One UI would put Samsung's recovery back over yours.

Sections 1 and 2 do the same over the cable (rehearsed on files).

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

On 2026-12-27 it took 17 seconds from the kernel's start to `sys.boot_completed`.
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

The proof for the recovery is the next step, which goes through it: yours comes up, not Samsung's (so it was).

## 5. Root

With `ROOT` set in the config, the root is part of the system image, and nothing else is flashed for it: `init_boot` stays Samsung's.
A service loads it in the first moment of Android's `init` (done on 2026-12-27).
A start with it that ends before the phone has been up for a minute is followed by one without it, and a notification says so; the one after that tries again (done, with that end played).
So the root, or a module of its, can't make the phone loop, and a start that fails says by itself whether it was the root.

The manager app is the APK of the same SukiSU Nova release, v3.0.0; the module finds it by itself.

```sh
adb shell su -c s24u-root
```

| Line | Right is |
|---|---|
| `root` | `loaded, version 35000` |
| `note` | `none`, a minute after the start |

An app without root can't ask for it: it finds no `su` at all and says so. Root is given to it first, in the manager's Superuser list.
That list goes stale in v3.0.0: an app installed while the manager runs is missing until the manager is force-stopped, since Android doesn't tell it of the new app (measured). The fix is offered to SukiSU Nova as [#1104](https://github.com/SukiSU-Nova/SukiSU-Nova/pull/1104).
Until a release has it, a small script closes the manager in the background whenever an app came or went:

```sh
adb push root/nova-refresh.sh /data/local/tmp/
adb shell "su -c 'mkdir -p /data/adb/service.d; cp /data/local/tmp/nova-refresh.sh /data/adb/service.d/; chmod 755 /data/adb/service.d/nova-refresh.sh; /data/adb/service.d/nova-refresh.sh'"
```

It runs at once (done), and SukiSU starts it again at every boot (read).

The guard of the bootloader's partitions runs at every start, with the root or without ([lock.md](lock.md)); to ask it takes the root.
See that it is right, now and after every new image:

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
