# zenfox

Zen-style workspaces and styling for regular Firefox (162 or later).

- `extension/`: workspaces, each with its own tabs, icon and theme, plus media cards
- `profile/`: Firefox settings (`user.js`) and CSS (`userChrome.css`)

## Try it

    python3 scripts/preview.py

This opens Firefox with a separate profile, so your own profile isn't touched.

## Install

1. Quit Firefox and run `scripts/install.sh "<profile folder>"`. The folder is listed in `about:profiles` as Root Directory.
2. Open `about:debugging#/runtime/this-firefox`, choose "Load Temporary Add-on" and pick `extension/manifest.json`.

A temporary add-on is removed when Firefox quits. To keep it installed, it has to be signed by Mozilla.

The first time tabs are hidden, Firefox asks about it. Choose "Keep Tabs Hidden".

## Spaces menu

Click … next to the space's name to rename, unload, create or delete spaces. When the sidebar is collapsed, the button is in the toolbar. Click the icons at the bottom of the sidebar to switch, and drag them to reorder. With an icon focused, Option+Left or Right moves it. Unloading frees the memory of a space's tabs in that window; they load again when you open them.

## Themes

Choose Theme… in that menu.

- Drag the large dot to change the colors, and click the pad to move it there. Right-click a dot to remove one.
- The slider sets the color strength.
- Drag the handle around the dial to set the texture strength, and click the dial to change the texture.

## Media

YouTube and YouTube Music get full controls above the workspace icons. Other tabs with sound get mute, go to tab and dismiss.

## Shortcuts on macOS

- Ctrl+1 to Ctrl+9: switch to that workspace
- Ctrl+Shift+Right or Left: next or previous workspace

Change them in `about:addons`, under the gear menu.

## Test

    for suite in workspaces strip picker media unload space_menu; do python3 tests/test_$suite.py; done

## License

`extension/zen` contains code and images from Zen Browser under the Mozilla Public License 2.0. See `extension/zen/NOTICE`.
