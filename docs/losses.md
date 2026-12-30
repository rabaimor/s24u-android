# What One UI has and a plain Android lacks here

Google's Android over Samsung's vendor half, part by part.
"Measured" was seen on an SM-S928B with this image on 2026-12-27, "reported" is what others saw on this phone family, "read" is from files.

| Part | On this image | What brings it back |
|---|---|---|
| Wi-Fi, mobile data | Wi-Fi finds networks, 5G registers (measured); data itself not tried | nothing needed |
| GPS, NFC, sensors, vibration | Android finds them all (measured); not each one tried | nothing needed |
| Calls | work (measured); over which network is not known yet | |
| Calls over 4G and Wi-Fi | lost: Samsung's part for them is a One UI app (read) | LineageOS's open IMS, built in as a system app |
| SMS | sending works, from the phone app (measured); Google's own Messaging app doesn't | another app: [after.md](after.md) |
| USB drives, hubs, ethernet by USB | a card reader and ethernet on a hub work (measured) once the kernel gets One UI's word for "unlocked" | a line of the recipe |
| Bluetooth | on and stable since LE Audio is off (measured); sound not tried yet | |
| Fingerprint | its menu is in the recipe; enrolling failed on an S24+; the reader lies at x 572 to 868, y 2239 to 2535 of the 1440 by 3120 glass (measured) | LineageOS's own service |
| Automatic brightness | works, with LineageOS's curve for this panel (measured: the sensor reads the light and the screen follows; how well it suits is a matter of use) | nothing needed |
| 120 Hz | the panel offers it (read); maybe not the default | one setting |
| Size of everything on screen | right, 600 dpi by the recipe (measured) | nothing needed |
| Double tap to wake | lost (reported) | one write by root |
| Always-on display | off | one setting in an overlay |
| S Pen | writes as a pen (inferred); its button's gestures lost | LineageOS's `SPenActions` |
| Camera | with `ALL_LENSES`, a camera app reaches the main, the ultrawide and both telephoto lenses, RAW on each, 4K video and slow motion (measured, with a port of Google's camera app); without it, and in Android's plain app, one camera with one button | an app that can use them; which lenses an app shows is its own matter |
| Samsung's own camera modes: 200 MP, Log, its processing | lost with One UI's apps (read: the driver offers 200 MP to Samsung's app alone) | open: Expert RAW and Samsung's camera app, which look for One UI's code |
| e-SIM | lost | OpenEUICC and LineageOS's slot switcher |
| Reverse wireless charging | its switch is gone | one write by root |
| Google Wallet, some banks | refuse an unlocked phone | nothing sure |
| DeX, Samsung Wallet, Pass, Secure Folder, Galaxy AI | lost with One UI | nothing |

## Where this comes from

- An SM-S928B with plain Android 14, 15 and 16, July 2025: calls, mobile data, Wi-Fi and Bluetooth worked on all, SMS on 14 alone. https://github.com/TrebleDroid/treble_experimentations/issues/196
- An S24+, May 2024: no fingerprint, no double tap to wake, no automatic brightness, no SMS over 5G. https://github.com/TrebleDroid/treble_experimentations/issues/114
- LineageOS 24.0 for this very model, Android 17, where most of the fixes come from. https://github.com/Exynoobs/android_device_samsung_e3q and https://github.com/Exynoobs/android_device_samsung_sm8650-common
