# What One UI has and a plain Android lacks here

Google's Android over Samsung's vendor half, part by part.
None of it was tried with this image yet.
"Reported" is what others saw on this phone family, "read" is from files, "unsure" waits for the first start.

| Part | On this image | What brings it back |
|---|---|---|
| Wi-Fi, mobile data | work (reported) | nothing needed |
| GPS, NFC, sensors, vibration | should work, all by Android's standard (read) | nothing needed |
| Calls | work over 2G (reported); one S24 Ultra had no sound in calls | |
| Calls over 4G and Wi-Fi | lost: Samsung's part for them is a One UI app (read) | LineageOS's open IMS, built in as a system app |
| SMS | unsure: failed on Android 15 and 16 | the modem writes the SMS centre's number in Samsung's form; TrebleDroid's fix sits in the phone app's code |
| Bluetooth audio | should work: its settings are in the recipe | |
| Fingerprint | its menu is in the recipe; enrolling failed on an S24+; the reader lies at x 572 to 868, y 2239 to 2535 of the 1440 by 3120 glass (measured) | LineageOS's own service |
| Automatic brightness | none; by hand works | LineageOS's file for this panel |
| 120 Hz | the panel offers it (read); maybe not the default | one setting |
| Size of everything on screen | small if Android takes the full 1440, since vendor says 450 dpi for 1080 | `wm density 600` |
| Double tap to wake | lost (reported) | one write by root |
| Always-on display | off | one setting in an overlay |
| S Pen | writes as a pen (inferred); its button's gestures lost | LineageOS's `SPenActions` |
| Camera | Android's plain camera; Samsung's app and processing lost; which lenses show is unsure | LineageOS patches the list of cameras |
| e-SIM | lost | OpenEUICC and LineageOS's slot switcher |
| Reverse wireless charging | its switch is gone | one write by root |
| Google Wallet, some banks | refuse an unlocked phone | nothing sure |
| DeX, Samsung Wallet, Pass, Secure Folder, Galaxy AI | lost with One UI | nothing |

## Where this comes from

- An SM-S928B with plain Android 14, 15 and 16, July 2025: calls, mobile data, Wi-Fi and Bluetooth worked on all, SMS on 14 alone. https://github.com/TrebleDroid/treble_experimentations/issues/196
- An S24+, May 2024: no fingerprint, no double tap to wake, no automatic brightness, no SMS over 5G. https://github.com/TrebleDroid/treble_experimentations/issues/114
- LineageOS 24.0 for this very model, Android 17, where most of the fixes come from. https://github.com/Exynoobs/android_device_samsung_e3q and https://github.com/Exynoobs/android_device_samsung_sm8650-common
