# s24u-android

Android 18, straight from Google, on the Galaxy S24 Ultra, SM-S928B: no One UI, and root if you want it.

**It's a recipe, not a download.** Google's and Samsung's files aren't mine to pass on, so you download both, and one command turns them into an image for your phone and checks it first.

**Where it stands, 2026-12-30:** Android 18 Beta 2 (DP21.261204.009) runs on my phone since 2026-12-27, over One UI 8.5's drivers of July 2026 (S928BXXS6DZG1).
That is one phone and one Samsung build, and a beta of Android.

**New since 2026-12-28:**

- **The camera:** apps reach every lens, with RAW and slow motion. The lenses were hidden from every app but the ones One UI chooses.
- **Automatic brightness** works, and the **side button** can be yours.
- **USB:** drives, hubs and ethernet adapters work. Samsung's kernel blocked them, since it waits for a word from One UI; the recipe now gives it. On an image built earlier, one line with the root does the same: [docs/after.md](docs/after.md).
- **Root:** SukiSU's list of apps missed newly installed ones. I offered the fix to SukiSU ([#1104](https://github.com/SukiSU-Nova/SukiSU-Nova/pull/1104)), and until it is released, a small script here works around it: [docs/flash.md](docs/flash.md), section 5.
- **A kernel of my own** runs on my phone since that day: 6.1.187, with SukiSU built in. It isn't part of this recipe, which keeps Samsung's.

| Works | Not yet |
|---|---|
| Calls, and sending an SMS | Android's plain camera app has one button and one lens; use another one |
| **The camera,** in an app that can use it: main, ultrawide, both telephotos, RAW, 4K and slow motion | |
| Automatic brightness | |
| 5G registers, Wi-Fi finds networks, Bluetooth stays on | Samsung's own camera modes: 200 MP, Log, and One UI's processing |
| The screen at its full resolution, the lock screen, custom fonts | Calls over 4G and Wi-Fi |
| Root from the first moment of the start | Google's Messages app: an SMS that comes in may be lost, so use another one |
| | e-SIM, and everything that is One UI's own, such as DeX and Samsung Wallet |

The fingerprint reader, GPS, NFC and the S Pen are found by Android, but nobody has tried them yet.
The whole list, with what could bring each part back, is [docs/losses.md](docs/losses.md).

## Before you start

- **Everything on the phone is erased once,** when its data is formatted.
- **The phone must be unlocked,** [as my guide does it](https://github.com/rabaimor/s24u-unlock).
- **One wrong flash locks it again and erases it:** never flash a Samsung package with its `BL` file, and never take a Samsung update. [docs/lock.md](docs/lock.md) has the rest, read it first.
- Google Wallet and some banking apps refuse an unlocked phone.
- You build it on Linux, in a terminal.

Coming from a new phone? [docs/from-new.md](docs/from-new.md) is the whole way in ten steps.
Stuck, or did it work on yours? [Open an issue](https://github.com/rabaimor/s24u-android/issues).

## What it is

Android comes in two halves.
The system half is Android itself; the vendor half holds the drivers and settings of one phone.
Google publishes the system half alone as a GSI, a generic system image, made to run over any maker's vendor half.

This project keeps Samsung's vendor half as it is and changes Google's half only where the two don't meet.
Every change is a line in [recipe/](recipe/), so a new image of Google's is one command and not new work.
Nothing of Samsung's or Google's is in here: the build reads both out of the files you download.

## What you need

- An unlocked SM-S928B.
- A recovery that offers fastbootd or a root shell, and that formats the data. [OrangeFox for this phone](https://github.com/rabaimor/s24u-orangefox/releases/latest) is what I used, ready to flash.
- Google's zip: "ARM64", from https://developer.android.com/topic/generic-system-image/releases
- Samsung's firmware for the very build that is on the phone, the whole zip.
- A Linux computer with 40 GB free, Python 3.12, and these programs:

| Program | Package |
|---|---|
| `lz4` | lz4 |
| `dump.erofs` | erofs-utils |
| `e2fsck`, `resize2fs`, `debugfs` | e2fsprogs, 1.47 or newer |
| `avbtool`, `lpadd` | android-tools |
| `secilc` | SELinux's policy compiler, 3.10 or newer, since Android's rules use names older ones don't know |
| `aapt2` | the build-tools of Android's SDK |
| `openssl` | openssl |
| `apktool`, `java` | apktool 3.0 or newer and a Java runtime; for the left edge's gesture and the side button, with `git` |
| `git`, `curl`, `bwrap` | git, curl, bubblewrap; for the root alone |

No step needs root on the computer, and nothing is mounted.

## Using it

Copy the settings and fill them in; the yes-or-no ones are choices the build won't make for you:

```sh
cp config.default config
```

For root, if you want it, once; it says what to write into the config:

```sh
root/build <a folder>
```

Then, for every new image:

```sh
./build <Google's zip>
```

The first run takes Samsung's side out of the firmware and keeps it, a few minutes; later runs skip that.
The finished folder has the system image, the small images beside it, the script for the way without fastbootd, the checksums and a report.
Only a run without a single BAD leaves such a folder.

[docs/flash.md](docs/flash.md) is the way onto the phone, and the way back.
Once the phone runs, `./look` asks it what works and what doesn't, and `./compare` shows what was changed on it and is not in the recipe.

## What it changes in Google's image

- **Room.** The system grows into the space of the parts One UI needs and Google's Android skips, and every file gets its own blocks, so the system can be written to later.
- **Settings** One UI keeps in its own part and a plain Android lacks: Bluetooth's profiles, the mobile network with 4G and 5G, both SIMs.
- **Allowed system calls.** Samsung's lists are Android 14's; what Google allows its own codec service since then is added. Without it the kernel may kill a codec service, and the start hangs.
- **Two features named,** the fingerprint reader and the proximity sensor, which Samsung names in One UI alone.
- **An empty `/efs`,** where Samsung's radio, camera, audio and fingerprint parts expect their calibration.
- **Samsung's recovery stays out.** A small service in the vendor half puts Samsung's own recovery back at every start, over yours; it is stopped before it runs.
- **A guard.** An unlocked S24 Ultra hangs on one partition, `toolsfv`. That one and the bootloader's others turn read-only at every start, and a change of it sets off a notification while there is time to put it back.
- **The root,** if you want it: SukiSU Nova, its module built with [a patch](root/samsung.patch) for Samsung's kernel, since the released one resets this phone. A service loads it in the first moment of Android's `init`, before anything of Android's own runs, so it counts as a full boot root; a start with it that doesn't hold is followed by one without it, which says so.
- **The phone's front:** where the fingerprint reader and the camera's hole are. Without it the lock screen's clock and notifications lie over each other.
- **Custom fonts, optional:** a folder with a text font and an emoji font replaces Google's in the interface, in apps and in terminals. Google's stay in as the fallback for missing characters.
- **A writable system, optional:** Android maps it read-only at every start, though the table of `super` lets it be written. One step lifts that, so as root `mount -o remount,rw /` works. It stays read-only until asked.
- **The left edge for the recent apps, optional:** a back swipe from the left opens the recent apps, from the right it still goes back. A patch of SystemUI's code.
- **Two more options:** adb open from the first start, and a `/data` that is never encrypted. Both make a broken start easier to repair, and both let anyone holding the phone read it.
- **The side button, optional:** pressed twice it turns the torch on and off, held it plays and pauses, or either runs a script of yours. A patch of Android's core.
- **Every lens, optional:** One UI gives the single lenses only to apps it chooses. Here every camera app can open them, and the phone goes by its own name, SM-S928B.
- **Automatic brightness,** with LineageOS's curve for this screen.
- **A few policy rules,** so that Android's `init` may lay a file and a folder over the vendor half, which itself is never written, and so that the guard and the root's loader have a domain of their own.

Nothing of Google's is removed, but for the compiled code of a program this changes, which Android makes again itself.

## What it checks

- Every file against Google's own image: nothing differs but the list above.
- The two halves' SELinux rules compile together, as the phone compiles them at its first start.
- Every program of Samsung's finds every library and function it asks for.
- Google's side still carries what a vendor half of Android 14 needs.
- Our settings hold over Samsung's, and nothing writes the recovery.
- Every font Android's two lists name is there and opens, every family draws letters, and with custom fonts in, no character of Google's is lost.
- The root's module is the one with the patch and finds every function it needs in Samsung's kernel; the guard finds its programs, and our services their domain.
- Android still knows every setting laid over its own.
- What was patched reads back whole, and the camera library differs from Samsung's in two instructions alone.
- The new layout of the phone's `super` partition, tried twice on a copy and read back whole.

The same files in give the same image out, to the byte.

## The rest

| Path | What it is |
|---|---|
| [docs/from-new.md](docs/from-new.md) | the whole way, from a new phone to this one |
| [docs/flash.md](docs/flash.md) | onto the phone, the first start, the way back |
| [docs/lock.md](docs/lock.md) | what locks and erases an unlocked S24 Ultra again |
| [docs/losses.md](docs/losses.md) | what One UI has and this lacks, and what brings it back |
| [docs/how.md](docs/how.md) | what was read and measured, and where others got |
| [AGENTS.md](AGENTS.md) | the rules every change follows |
| `root/` | the root's module: a patch over SukiSU Nova's source, and its build; and the script that keeps its manager's list true |
| `lib/` | the build's parts, each with its use in its first lines |

## From others

- **debug-deng** wrote the patch that lets KernelSU run under Samsung's hypervisor, for a Galaxy Z Fold 6: https://github.com/debug-deng/ksu-f956b. `root/samsung.patch` is that patch, fitted to SukiSU Nova, with two additions of ours.
- **KernelSU** and **SukiSU Nova**, the root itself.
- **TrebleDroid**, who reported the codec service that Samsung's lists of system calls would kill.
- **Exynoobs**, whose LineageOS for this phone names what a plain Android lacks on it and whose brightness curve is in here (Apache-2.0), and **josephspurrier**, whose Android 17 on a Galaxy A53 needed the same empty `/efs`.

## Licence

GPL-3.0 or later, in [LICENSE](LICENSE): use it, change it, pass it on, and what you pass on stays open.
`root/samsung.patch` changes GPL-2.0 code of the kernel's side of KernelSU and stays under that licence.

This is not made or endorsed by Google or Samsung.
