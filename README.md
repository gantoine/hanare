# zenfox

Zen-style workspaces and styling for regular Firefox (162 or later).

- `extension/`: workspaces, each with its own tabs, icon and theme, plus media cards
- `profile/`: Firefox settings (`user.js`) and CSS (`userChrome.css`)

## Try it

You need [uv](https://docs.astral.sh/uv/).

    uv run scripts/preview.py

This opens Firefox with a separate profile, so your own profile isn't touched.

## Install

Download both files from the [latest release](https://github.com/gantoine/zenfox/releases/latest).

1. Open `about:profiles` and copy the Root Directory of the profile you use. Then quit Firefox.
2. Unzip `zenfox-profile-<version>.zip`, and in that folder run `scripts/install.sh "<Root Directory>"`.
3. Open Firefox, go to `about:addons`, click the gear, choose Install Add-on From File… and pick `zenfox-<version>.xpi`.

To update, do the same with the newer files. Your spaces and settings are kept.

The first time tabs are hidden, Firefox asks about it. Choose "Keep Tabs Hidden".

## Spaces menu

Click … next to the space's name to rename, clear, unload, create or delete spaces. While the sidebar is collapsed, click the space's icon in the toolbar instead. Clearing closes the space's tabs except folders and pinned tabs, and Cmd+Shift+T brings them back. Click the icons at the bottom of the sidebar to switch, and scroll over them to move to the next one, and drag them to reorder. With an icon focused, Option+Left or Right moves it. Unloading frees the memory of a space's tabs in that window; they load again when you open them.

## Settings

Click … and choose Settings… to change:

- Toolbar layout: a single toolbar puts the address bar in the sidebar, and multiple toolbars keep it on top
- Whether the tab list has a New Tab button, and whether it and new tabs go above the other tabs
- Whether … always shows
- Which tab you go to after closing one
- Whether links from pinned tabs open in a preview

The page is also in `about:addons`, under the extension's Preferences. These settings apply to every space.

With the address bar in the sidebar, the toolbar buttons move there too. They return to the top while the sidebar is collapsed.

## Create menu

Click + at the bottom of the sidebar to create a space, a folder or a new tab. A folder starts with a new tab in it. Right-click the folder to name it and choose its color. When the sidebar is collapsed, + opens a new tab.

## Space Routing

Space Routing… in the menu lists sites that belong to a space. When a new tab opens one of them, it moves there. Tabs that already show a page and previews stay where they are.

## Pinned tabs

- Closing a tab returns you to the tab you used last in that space.
- Links from a pinned tab to another site open in a preview. Close it, or use the button below to keep it as an ordinary tab.
- Right-click a pinned tab and choose Zenfox to go back to the page you pinned, or to pin the current page instead.

## Themes

Choose Theme… in that menu.

- Drag the large dot to change the colors, and click the pad to move it there. Right-click a dot to remove one.
- The slider sets the color strength.
- Drag the handle around the dial to set the texture strength, and click the dial to change the texture.

## Media

Other tabs with sound get a card above the space icons, even when they're in another space. Use it to go to the tab, mute it or dismiss the card. Use your keyboard's media keys to pause and skip.

## Shortcuts on macOS

- Ctrl+1 to Ctrl+9: switch to that workspace
- Ctrl+Shift+Right or Left: next or previous workspace
- Cmd+Shift+K: clear the space's unpinned tabs

Change them in `about:addons`, under the gear menu.

## Test

The tests use a sidebar on the left. Set `SIDEBAR=right` to test the right.

    for suite in tests/test_*.py; do uv run "$suite"; done

## Release

1. Run the tests. GitHub only runs Mozilla's checks, because the tests need Firefox on a Mac.
2. Raise `version` in `extension/manifest.json`, then commit and push.
3. Push a tag with the same version:

       git tag 0.7.1 && git push origin 0.7.1

The workflow has Mozilla sign the extension as unlisted, so it isn't in the add-on store, and publishes a release with the files above. It needs the repository secrets `WEB_EXT_API_KEY` and `WEB_EXT_API_SECRET` from [addons.mozilla.org](https://addons.mozilla.org/developers/addon/api/key/).

Mozilla signs each version only once. If signing worked but a later step failed, download the signed file from Mozilla or raise the version.

## License

`extension/zen` contains code and images from Zen Browser under the Mozilla Public License 2.0. See `extension/zen/NOTICE`.
