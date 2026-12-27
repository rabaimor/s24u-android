# Onto the phone, and back

The plan for the first flash.
Every step was read or rehearsed on files; none has run on a phone yet, and what each one shows is written here once it has.

Read [lock.md](lock.md) first.
**The data goes:** the phone is formatted once, so save what you want to keep.

## Before

- The phone runs the very Samsung build the folder was made with: `getprop ro.build.version.incremental` names it, and the folder's name ends in it.
- The recovery starts, offers fastbootd or a root shell, and its "Format Data" makes `/data` a plain f2fs with casefolding, project quotas and compression, which Samsung's vendor half counts on.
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

## 4. The first start

It can take several minutes.
With adb open in the config, the computer gets a shell long before the screen is ready.
Read first:

| Line | Right is |
|---|---|
| `getprop ro.crypto.state` | `unsupported`: nothing is encrypted |
| `getprop ro.boottime.vendor_flash_recovery` | empty: Samsung's recovery was not put back |
| `getprop init.svc.media.swcodec` | `running` |
| `wm size`, `wm density` | whether 450 dpi fits the size |
| `getprop gsm.sim.state` | `LOADED` |

## 5. Root, after a start without it

So a start that fails says which of the two it was:

```sh
fastboot flash init_boot init_boot-root.img
```

Then the manager app from the same SukiSU Nova release.
`init_boot-samsung.img` is the way back from it.

## The way back to One UI

Samsung's `super.img.lz4`, from the firmware's AP package, and `vbmeta.img.lz4`, from its BL package, alone in a tar of their own, through Download mode; then the data is formatted again.
**Those two files alone.**
Never the BL package itself: its bootloader would lock and erase the phone.
