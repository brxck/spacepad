# SpacePad

A Linux desktop mapper for the 3Dconnexion SpaceMouse Wireless. Developed
against the USB device 256f:c62e on Bazzite DX GNOME. Other receivers need
to expose a matching six-axis evdev node. Bluetooth and dongle operation
have not been verified.

## First run

From a desktop terminal run `cd ~/dev/spacepad && ./run`. The script checks
device access and opens the editor. No background service or root access.
Run `./install-launcher` once for an optional GNOME app entry pointing at
this folder. Remove it with
`rm "${XDG_DATA_HOME:-$HOME/.local/share}/applications/spacepad.desktop"`.

1. Move one axis at a time in preview. Left of center means negative.
   Check each side button. Release the cap before starting.
2. Choose Analog for X/Y left stick and A/B buttons, or WASD for A/D,
   W/S and Space/Left Shift. Flip Y if pushing forward moves backward.
   Unused axes are intentionally off to prevent accidental input.
3. Select Start output before launching a game. Keep SpacePad running.
   For analog, select SpacePad Gamepad in the game or Steam controller
   settings and bind it if prompted. The physical controller may still
   appear in device lists. In WASD mode the virtual keyboard sends keys
   to whichever window has focus. Avoid typing in other apps while active.
4. Stop output to edit. Escape works with the editor focused. Switching
   profiles, unplugging, or closing the window stops output. After reconnect
   start again manually. Some games only scan controllers at launch.

## Tuning

Each axis can drive one analog destination plus independent actions in
each direction. Triggers use the positive half after Flip. Gain scales
travel, higher curves soften small movements, and dead zone ignores
small input around center. Press is the shaped magnitude required for a
digital action. Release occurs at 75% of that threshold to avoid chatter.
For example, set Twist to Right X for steering, or assign Q/E to its
negative/positive actions for leaning. Mixed keyboard/gamepad input
depends on game support.

Save profile under a new name per game. Reusing a name replaces it.
Profiles live in `~/.config/spacepad/profiles.json` (respects XDG_CONFIG_HOME).
Startup always previews factory Analog. Select a saved profile to load it.
Defaults buttons load settings into the editor without saving.

## Development and troubleshooting

Use host /usr/bin/python3 with tkinter and python-evdev, already present
on this Bazzite install. Run `/usr/bin/python3 -m unittest -v` here.
mapper.py handles discovery, mapping and output. spacepad.py handles Tk,
evdev frames, exclusive input grab and reconnects. Tests simulate output.

If output fails, check `getfacl /dev/uinput /dev/input/eventN` with the
event path printed by ./run. This host ships active-seat uaccess rules
for both nodes. Run from the local logged-in desktop. If the device is
busy close competing mappers. Avoid running the GUI as root or making
uinput world writable. For missing devices check the USB cable and
`cat /proc/bus/input/devices`. A sandbox may expose sysfs while hiding
the device files.
