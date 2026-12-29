# What to do on the running phone

The image, and this page: together they give the same phone to everyone with an SM-S928B.
A fix that the image can carry goes into the recipe instead, and its line here goes away.

| What | Why | The line, in a shell of the phone | Since |
|---|---|---|---|
| Another app for SMS, made the default one | Google's own Messaging in this beta doesn't ask for two rights that 18 demands of an SMS app, `RECEIVE_WAP_PUSH` and `READ_CELL_BROADCASTS`. So it is never taken as the default, asks for that again and again, and an SMS that comes in may be lost (measured) | which app: not chosen yet | DP21.261204.009 |
| Wi-Fi on | it is off after the first start | `cmd wifi set-wifi-enabled enabled`, or in the settings | DP21.261204.009 |
| With the root, on an image built before 2026-12-29: USB devices let in, once per start | Samsung's kernel blocks them until One UI reports the screen lock ([how.md](how.md)) | `echo SUNNY_WORK_MODE > /sys/class/usb_notify/usb_control/usb_sl` | S928BXXS6DZG1 |
| With the root: a script that keeps the manager's list of apps true | SukiSU Nova v3.0.0 isn't told of newly installed apps (measured), [#1104](https://github.com/SukiSU-Nova/SukiSU-Nova/pull/1104) | [flash.md](flash.md), section 5; not needed once a release has the fix | SukiSU Nova v3.0.0 |

Tried and of no use, so nobody tries it again:

- `appops set com.android.messaging RECEIVE_WAP_PUSH allow`: the right hangs on the app's own list, and the line changes nothing.
