# What was read and measured, and where others got

For Android 18 Beta 2, DP21.261204.009, over S928BXXS6DZG1.
"Measured" is on the files or on a phone running One UI; "read" is in a source.

## Does it fit?

| Question | Answer | Known by |
|---|---|---|
| Does 18 still support a vendor half from Android 14? | yes, its list for level 8 is Android 17 QPR3's, byte for byte | measured |
| Do the two halves' SELinux rules compile together? | yes; the control was Samsung's own pair | measured, a check of the build |
| Are the old libraries, VNDK 34, there? | yes | measured, a check |
| Does it start the HIDL service manager? | yes | measured, a check |
| Is a system on ext4 taken? | yes, a line of Samsung's fstab says so | measured, a check |
| Do Samsung's programs find what they ask for? | yes, all 1,646; six loose ends are the same under One UI | measured, a check |
| Does it need another kernel? | no: Samsung's 6.1.145 stays; 18's list for Android 14 devices names 6.1 | measured |
| Does Samsung's process guard, DEFEX, stand in the way? | its kernel says "Device is unlocked and DEFEX will be disabled" | read |
| Can Samsung's start scripts wait without end? | no: each wait is ended by Samsung's own parts or by the HIDL manager | read |
| Which mount can stop the main services? | only `/data`'s | read, the fstab |

## The recipe's reasons

- **Settings go into product's `build.prop`:** `init` reads it last, so it holds over Samsung's vendor half, which says 1 for `ro.adb.secure` and `mtp` for USB (read in Android's source and in 18's own `init`; the values measured).
- **The fstab is laid over in time:** both of Samsung's `mount_all` lines stand in later stages, `fs` and `late-fs`, and read the very path that is laid over (read, `init.target.rc`).
- **Samsung's recovery:** `vendor_flash_recovery` compares the recovery's checksum at every start and rebuilds Samsung's from a patch, as long as `boot` is Samsung's own (read, `install-recovery.sh`). `stop` on a service that hasn't started keeps it from starting with its class (read, Android 17's `service.cpp`).
- **The lists of system calls:** TrebleDroid saw a codec service killed for one missing call on a Tab S6, which hung the start and left the storage unmounted (reported).
- **The guard** runs with the root's own rights, `u:r:ksu:s0`, which are there before `init`'s second half starts (read, SukiSU Nova 3.0.0). On a phone without them `init`'s child ends and nothing else happens (read, `service.cpp` and `reboot_utils.cpp`).
  Android takes a notification that root posts, says "exit 0" and drops it; posted as the shell it shows (measured, Android 14 on a Galaxy A53). So the notification has a service of its own.
  Tried with 18's own shell and tools on that phone, on stand-in partitions; `init`'s two services for it wait for the first start with the root.
- **Fonts:** 18 reads `font_fallback.xml`; `fonts.xml` is the same list for programs that read it themselves, so both change together (read, `SystemFonts.java`). `fonts_customization.xml` can only add names, not replace `sans-serif` (read, `FontListParser.java`).
  The interface asks for `sans-serif`, `roboto`, `monospace` and names like `google-sans` that no list here has, which fall back to `sans-serif` (measured in the image's programs).
  A character goes to the family a program asked for if that has it, then to the best of the rest. Before U+FE0F, a font that names the pair beats one that only has the character, whatever their order (read, `FontCollection.cpp`): an emoji font of yours that lacks such pairs shows as Google's there, and the build says how many.
  Google's own first font moves to the end of the list, where it still draws what yours lacks.
- **The policy compiler's options and order** are `init`'s own (read, `selinux.cpp`). 18's extra lists for file labels are left out, as `init` leaves them out for a vendor half this old.

## The table of `super`

- 14,105,444,352 bytes. One UI's `system` takes 8.9 GB of it, `product` 1.4 GB, `system_ext` 226 MB, and 1.4 GB were never used.
- 18's own list skips Samsung's `product` and `system_ext`, so both go, and `system` gets 11,521 MiB, about 10 GB of it free.
- It then lies in four pieces around Samsung's other parts, which don't move.
- A partition made by fastbootd lands in the group `default`, without Samsung's limit (read, `commands.cpp`).

## Others who did it

- **Android 17 on this model:** LineageOS 24.0 for the SM-S928B, unofficial, of November 2026: https://exynoobs.github.io/OTA/devices/e3q.html
  Its change list names what a plain Android needed here: calls over 4G and Wi-Fi by its own IMS, automatic brightness, S Pen gestures, e-SIM, audio.
- **Google's own Android 17 on a Galaxy A53:** https://gist.github.com/josephspurrier/63596ccb610df093683b22e2563c6abf
  An `/efs` folder was one of its three edits. Calls over 4G came back once Samsung's IMS was ported.
- **Native Linux on this phone,** another road: https://github.com/eltunx/s24ultra-linux
  Its guide flashes a whole Samsung package, bootloader included, which locks an unlocked phone again: [lock.md](lock.md).
