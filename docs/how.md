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
- **The guard and the root's loader** run in a domain of our own, `u:r:s24u:s0`, which only `init` can start something in; it is refused nothing, only noted. So the guard works without the root, and before it (measured).
  `system_server` needs three rules to answer it: without them the `cmd` that posts the notification fails without a word (measured).
  Android takes a notification that root posts, says "exit 0" and drops it; posted as the shell it shows (measured). So the notification has a service of its own.
- **The root is not the released module.** Samsung's hypervisor allows no write into the kernel's own tables. SukiSU Nova 3.0.0 as released writes its hook into the table of system calls. Loaded before `init` or late, the kernel's last line is "patch syscall 42", and the phone resets without another word (measured, `/proc/last_kmsg`).
  `root/samsung.patch` leaves the tables alone and listens by kprobes, hands new credentials to the kernel's own protected store, and tells DEFEX about them. It was made for KernelSU 3.3.1 on a Z Fold6, https://github.com/debug-deng/ksu-f956b, and is fitted to Nova here, with one listener more: 18's shell starts programs with `execveat`, and without it `su` is there but doesn't start (measured).
  It is loaded by a service of ours at `early-init`, not by a patched `init_boot`: there the module would hook into `init` itself through those tables. `early=1`, an option of the patch, tells Nova that nothing of Android's own has run yet, so it calls itself a boot root and not "jailbreak mode"; it adds its stages to `init.rc` by itself, so `recipe/s24u-root.rc` has none of them: lines of ours for them ran every script and module twice, until 2026-12-30 (measured: the service starts 2.2 s after the kernel, Nova's `post-fs-data` runs before `zygote` at 5.1 s, and Android is up after 10 s).
  Nova's parts that hide by writing into tables, for mounts and for SELinux, stay off (measured, "patch_text disabled"), and its KPM is left out.
  First tried in the recovery, whose kernel is the same, with 3,000 program starts and `su` 60 times, four at once; then in 18 (measured).
  It costs a little at every program start and file lookup: a search through `/system` took about 100 ms instead of 85 (measured, as the shell).
- **Samsung's list of signatures,** `vendor_mac_permissions.xml`, says which app's signature gets which SELinux rights. One of its 151 entries names a package alone, `com.att.iqi`. 18 skips a package's line, finds that entry empty and refuses every list, and Android's main process ends over and over (measured, the first start). Ours is the same file without such entries, laid over Samsung's; the build reads all the lists as 18 does.
- **USB drives, hubs and keyboards** need one word at the start. Samsung's module `usb_notify_layer` has a guard for the locked screen and learns the lock's state from One UI, through `/sys/class/usb_notify/usb_control/usb_sl`. A plain Android never writes there. When Samsung's wait at the start is over, 12.8 s after the kernel, a state that is still `SKY_DEFAULT` makes the module block the port's host side (read in the module's machine code, S928BXXS6DZG1; measured, `/proc/usblog` says "disable_host_notify blocked", and later "host_id blocking" at every hub). The hub gets power and Android calls the port a host, but no device ever appears.
  `SUNNY_WORK_MODE` is One UI's word for "unlocked". Written into the running phone, it lifted the block at once, and a hub with a card reader and ethernet worked (measured). `CLOUDY_WORK_MODE` and `RAINY_RESTRICT_MODE` are its words for a locked screen (read).
  The recipe writes the word once, at every start. So USB devices also work while the screen is locked, as on other plain Androids; Samsung's guard for the locked screen is gone with One UI.
- **LE Audio is off.** Samsung's sound part offers only Samsung's own form of Android's interface for it, and Google's Bluetooth ends whole, every three seconds, when its broadcasting part finds none (measured). The older kinds of Bluetooth sound don't ask for it.
- **The size on screen:** Samsung's 450 dpi is meant for a width of 1080. Android runs the panel at 1440, so ours is 600 (measured: 450 makes everything too small).
- **`super-menu.img`** is in Android's packed format, which has a piece that says "leave what is there". So it carries no byte of Samsung's. OrangeFox's own `simg2img` kept those places as they were, first on a small stand-in, then on the phone (measured).
- **Fonts:** 18 reads `font_fallback.xml`; `fonts.xml` is the same list for programs that read it themselves, so both change together (read, `SystemFonts.java`). `fonts_customization.xml` can only add names, not replace `sans-serif` (read, `FontListParser.java`).
  The interface asks for `sans-serif`, `roboto`, `monospace` and names like `google-sans` that no list here has, which fall back to `sans-serif` (measured in the image's programs).
  A character goes to the family a program asked for if that has it, then to the best of the rest. Before U+FE0F, a font that names the pair beats one that only has the character, whatever their order (read, `FontCollection.cpp`): an emoji font of yours that lacks such pairs shows as Google's there, and the build says how many.
  Google's own first font moves to the end of the list, where it still draws what yours lacks.
- **A writable system:** the table of `super` lets `system` be written, yet its map comes up read-only at every start; what does that isn't traced. The same map is loaded again without the flag once `/data` is there, with the root (measured, through a restart).
  It has no journal, on purpose: a start maps it read-only, and there ext4 can't replay one, so a crash while it was writable would leave a system that doesn't mount (measured on the phone's kernel: with a journal "recovery required on readonly filesystem", without one the same copy mounts).
- **The left edge's gesture:** Android has one back gesture and runs it on both edges. In SystemUI's `DisplayBackGestureHandlerImpl`, the left edge sends the recent apps' key instead, skips the areas apps mark off limits, which on the home screen is the whole edge, and shows no preview of going back (measured). The package keeps Google's signing block: on the system partition Android reads the certificate and does not hold the files against it (measured). Its compiled code would no longer fit, so it goes.
- **Automatic brightness:** the light sensor is there; Android is only told it has none. The recipe's overlay says it has one, with LineageOS's curve for this panel (measured, 387 lux read and followed).
- **The side button:** a double press and a hold end in Android's core, `services.jar`. Patched, each sets a property, and `init` runs a script for it, so nothing of ours keeps running (measured). The torch's file reads 0 when off, 9 before anybody wrote to it, and 3 when on.
- **Every lens for every app:** Samsung's camera provider has a short list of cameras and a full one, and only One UI asks for the full one, for the apps it chooses. The short one now answers with the full one, as LineageOS's provider does with its `EXTRA_IDS`: two instructions of one library, whose copy lies over Samsung's (measured: 14 cameras instead of 5). The first of the two has to stay a landing mark for calls, or the provider dies of SIGILL (measured).
  An app also goes by the phone's name: a port of Google's camera showed no extra lens on an "AOSP on ARM64" (measured), so the model is SM-S928B. The maker stays "unknown": with "samsung", the plugin of a Galaxy Watch looked for One UI's code and crashed (measured).
  The same provider loads Samsung's picture processing only where the system's brand is "samsung" (read; measured, it loads). Android's plain camera app gets nothing of it: the driver passes such an app by (measured).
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
