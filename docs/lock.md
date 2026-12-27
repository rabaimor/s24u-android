# What locks an unlocked S24 Ultra again

On this phone an unlock is not for good.
A lock erases everything on it, and a build newer than the way that opened it may not open again.
So this page comes before every flash.

"Read" means read in the bootloader's code, "measured" done or read back on one phone, "inferred" a conclusion from the two.

## Which bootloader runs decides it

Samsung's bootloaders of One UI 8 and later set the lock again at every start (read, in July 2026's S928BXXS6DZG1).
So an unlocked S24 Ultra stays unlocked only while an older bootloader runs.

On a phone opened the way of https://github.com/keyarr/oems24-audit/issues/10, that older bootloader lies in the partition `toolsfv`.
If it goes from there, the phone's own bootloader starts instead, locks the phone and erases it (inferred).
A broken file there is worse than a lock: no Android and no Download mode (inferred).

## What would do it

| What | How to stay clear |
|---|---|
| A Samsung package with a bootloader, the `BL` part, or a Samsung update | never flash one; only the single images named in [flash.md](flash.md) |
| Anything written into `toolsfv` or another bootloader partition, or over the whole disk | check the name in every `dd` line; a guard is below |
| The lock question in Download mode's warning screen | a long press of Volume up opens it, and one more press locks and erases; to go on, press Volume up short, or enter Download mode by `adb reboot download` |

## What doesn't

- Flashing or breaking `system`, `super`, `vbmeta`, `boot`, `init_boot`, `vendor_boot`, `recovery` or the data: the lock stands in the phone's secure storage, and only the lock screen writes it (read, in S928BXXS4BYH2).
- The switch "OEM unlocking", should a new system show it off: that bootloader asks the lock itself first (read).

## What refuses an image without locking anything

- Samsung's Auto Blocker: with it on, Download mode takes nothing (read). Turn it off in One UI before the first flash.

## A guard

A partition can be set read-only until the next restart, so that a stray write ends in "Operation not permitted".
In a root shell, in the recovery or in Android:

```sh
blockdev --setro /dev/block/by-name/toolsfv
```
