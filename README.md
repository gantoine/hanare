<h1 align="center">
  <img src="extension/icons/icon.svg" height="128" alt=""><br>
  Hanare<br>
  <sup><sub>Zen-style spaces and styling for vanilla Firefox</sub></sup><br>
  <a href="https://addons.mozilla.org/firefox/addon/hanare@gantoine.com/"><img src=".github/images/add-to-firefox.svg" height="44" alt="Add to Firefox"></a>
</h1>

<p align="center">
  <img src=".github/images/screenshot.png" alt="A Firefox window with a gradient theme. The sidebar shows pinned tabs, the tabs of the Travel space and the icons of four spaces.">
</p>

## Try it

You need [uv](https://docs.astral.sh/uv/). Then run:

    uv run scripts/preview.py

This opens Firefox with a separate profile, so your own profile isn't touched.

## Install

Get the extension from the [Firefox add-on store](https://addons.mozilla.org/firefox/addon/hanare@gantoine.com/). Firefox keeps it up to date.

Then add the Zen styling, which an extension can't install:

1. Open `about:profiles` and copy the Root Directory of the profile you use. Then quit Firefox.
2. Download `hanare-profile-<version>.zip` from the [latest release](https://github.com/gantoine/hanare/releases/latest) and unzip it. In that folder, run `scripts/install.sh "<Root Directory>"`.
3. Open Firefox again.

To update the styling, do the same with the newer file. Your spaces and settings are kept.

The first time the extension hides tabs, Firefox asks whether to keep them hidden. Choose "Keep Tabs Hidden".

## Spaces menu

Click … next to the space's name to rename, clear, unload, create or delete spaces. While the sidebar is collapsed, click the space's icon in the toolbar instead.

- Clearing a space closes its tabs, except pinned tabs and tabs in folders. Cmd+Shift+T brings them back.
- Unloading a space frees the memory its tabs use in that window. The tabs load again when you open them.

Each space has an icon at the bottom of the sidebar:

- Click an icon to switch to that space, or scroll over the icons to move to the next or previous one.
- Drag an icon to reorder the spaces. When an icon is focused, Option+Left or Option+Right also moves it.
- Drag a tab, or several selected tabs, onto another space's icon to move them there.

## Settings

Click … and choose Settings… to change:

- Toolbar layout: a single toolbar puts the address bar in the sidebar, and multiple toolbars keep it on top
- Whether the tab list has a New Tab button, and whether it and new tabs go above the other tabs
- Whether the … button is always visible
- Which tab you go to after closing one
- Whether links from pinned tabs open in a preview

You can also open the settings from `about:addons`, under the extension's Preferences. They apply to every space.

When the address bar is in the sidebar, the toolbar buttons move there too. They return to the top while the sidebar is collapsed.

## Create menu

Click + at the bottom of the sidebar to create a space, a folder or a new tab. A folder starts with a new tab in it. Right-click the folder to name it and choose its color. When the sidebar is collapsed, + opens a new tab.

## Space Routing

Space Routing… in the menu lists sites that belong to a space. When a new tab opens one of these sites, the tab moves to that space. Previews and tabs that already show a page stay where they are.

## Pinned tabs

- Closing a tab returns you to the tab you used last in that space.
- Links from a pinned tab to another site open in a preview. Close the preview, or click the button below the close button to keep it as an ordinary tab.
- Right-click a pinned tab and open the Hanare submenu to go back to the page you pinned, or to pin the current page instead.

## Themes

Click … next to the space's name and choose Theme… to change the space's colors and texture.

- Drag the large dot to change the colors, or click anywhere on the pad to move the dot there. Right-click a dot to remove one.
- The slider sets the color strength.
- Drag the handle around the dial to set the texture strength, and click the dial to change the texture.

## Shortcuts on macOS

- Ctrl+1 to Ctrl+9: switch to the space in that position
- Ctrl+Shift+Right or Ctrl+Shift+Left: next or previous space
- Cmd+Shift+K: clear the space's unpinned tabs

Change them in `about:addons`, under the gear menu.

## Test

The tests put the sidebar on the left. Set `SIDEBAR=right` to test with it on the right.

    for suite in tests/test_*.py; do uv run "$suite"; done

Set `FIREFOX_BIN` to test with another copy of Firefox, such as the beta.

GitHub runs the tests every night on the latest release and beta of Firefox, and opens an issue if they fail. A failure only on beta shows what the next Firefox update will break.

## Release

1. Run the tests. The release workflow only runs Mozilla's checks.
2. Raise `version` in `extension/manifest.json`, then commit and push.
3. Push a tag with the same version:

       git tag 0.7.1 && git push origin 0.7.1

The tag starts a workflow that has Mozilla sign the extension as unlisted, so it isn't in the add-on store. The workflow then publishes a release with the signed extension and the profile files. It needs the repository secrets `WEB_EXT_API_KEY` and `WEB_EXT_API_SECRET` from [addons.mozilla.org](https://addons.mozilla.org/developers/addon/api/key/).

Mozilla signs each version only once. If signing worked but a later step failed, download the signed file from Mozilla or raise the version.

## License

[Mozilla Public License 2.0](LICENSE). `extension/zen` contains code and images from Zen Browser under the same license. See `extension/zen/NOTICE`.
