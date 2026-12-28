# From a new phone to this one

The whole way, from an SM-S928B out of its box to the state this project describes: unlocked, OrangeFox as the recovery, Android 18 with root.
It holds no step of its own.
Each line names the page that has it, so a step changes in one place and this page stays short.

**Walked so far:** every step, on one SM-S928B, up to 2026-12-27, but never in one go from a new phone.
Whoever does that first finds what is missing here.

| | Step | Where it stands | Done when |
|---|---|---|---|
| 1 | Keep it off every network until its automatic updates are off, since a newer build can close the way for good | [the unlock guide](https://github.com/rabaimor/s24u-unlock), its first screen | its binary version is one the guide names |
| 2 | Samsung's DZG1 onto it, then the unlock, which erases it | the unlock guide, steps 0 to 5 | it has erased itself and starts anew |
| 3 | The automatic updates and Auto Blocker off again, since the erase turned them on | the unlock guide, step 6, and what it says to watch out for afterwards | both are off before it meets a network |
| 4 | OrangeFox, over Download mode; from here on no start into One UI, which would put Samsung's recovery back | [s24u-orangefox](https://github.com/rabaimor/s24u-orangefox), `docs/flash.md` | the keys lead into OrangeFox |
| 5 | On the computer: Samsung's firmware of the very build on the phone, Google's zip, `config` filled in, then `root/build` and `./build` | [README](../README.md), "Using it" | a finished folder, and no BAD |
| 6 | The image onto the phone, and the one format of its data | [flash.md](flash.md), "The short way", then section 3 | the checksums held before the flash |
| 7 | The first start, and `./look` | [flash.md](flash.md), section 4 | its first table is right |
| 8 | The root's app, then the root and the guard asked how they stand | [flash.md](flash.md), section 5 | both tables are right |
| 9 | What the image can't carry yet | [after.md](after.md) | its table is worked off |
| 10 | The question itself, is it the same: `./compare <the folder>` | its first lines | it finds nothing |

## What no two phones share

- **The partitions with a phone's identity and calibration,** `efs` and the modem's. A backup of them goes back onto the phone it came from, never onto another.
- **Your apps, their data, your accounts and settings.** No page here covers them.
- **`config`,** your choices and paths, which git doesn't track. The same `config` and the same downloads give the same image, to the byte.

## Where the way can end

- A phone that comes with a build the unlock guide doesn't name, or takes one by itself, may not open this way.
- The image was made for S928BXXS6DZG1 and ran on it alone. On another build of Samsung's, step 5 takes that build's firmware, and nobody has tried one (inferred).
