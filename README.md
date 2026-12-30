# ScreenExplorer, an add-on for NVDA

This add-on moves between the visible elements of an application according to their position on the screen, skipping empty areas. You can then click them. It helps with applications that are poorly accessible.

By Exatropic.

[Lire cette page en français](README.fr.md)

## Download

[Download the add-on: screenExplorer.nvda-addon](https://github.com/exatropix/ScreenExplorer/releases/latest/download/screenExplorer.nvda-addon)

NVDA 2026.1 or later is required. Open the downloaded file, accept the installation, then let NVDA restart.

## Tutorial: your first steps

This tutorial takes a few minutes. It uses the Windows Calculator, where nothing can go wrong. Everything then works the same way in your other applications.

### Step 1: start exploring

1. Open the Start menu, type "calculator", then press Enter.
2. Press NVDA+Shift+Enter.
3. NVDA says "Screen exploration, scanning", then the number of elements found, then the element you are on.

### Step 2: move around

1. Press the four arrow keys. You move from one element to its neighbour, as if you were sliding a finger over the screen. Empty areas are skipped.
2. When there is nothing more in a direction, NVDA announces the edge: "Top", "Bottom", "Left edge" or "Right edge".
3. To be sure you miss nothing, use Page Down: it goes through all elements one by one.

### Step 3: click

1. Go to the "Five" button. To get there faster, press the letter F until you hear it.
2. Press Space. NVDA says "Left click": the button is pressed and exploration closes.
3. Press NVDA+Shift+Enter again: you resume where you clicked.

For a right click, press Enter instead of Space.

### Step 4: choose from the list

1. While exploring, press F7. All elements appear in a list.
2. Press Tab to reach the "Filter" field, then type a few letters, for example "seven". The list only keeps what matches.
3. Press Enter to go to the element, then Space to click it. The "Left click" and "Right click" buttons of the list click directly.

### Step 5: leave the window

1. While exploring, press Control+Down Arrow. You now explore the rest of the screen: taskbar, desktop, other visible windows.
2. Press Control+Up Arrow to return to the window.
3. Press Escape to stop exploring.

### If something goes wrong

- The content of the window has changed: press F5 to scan again.
- Elements are missing: press Shift+F5 to add the text read from the image.
- NVDA says "Not clickable": press Space twice quickly to click anyway.
- You can no longer type: exploration is still active. Press Escape.

## Starting and stopping

In the application you want, press NVDA+Shift+Enter (main Enter key or numpad Enter). NVDA announces the number of elements found, then the starting element.

Escape, or the same shortcut, stops exploring. It also stops when you switch to another application.

You can change this shortcut in the NVDA menu, Preferences, Input gestures, "ScreenExplorer" category.

## Keys while exploring

These keys are the same on a laptop. Where the numeric keypad is mentioned, another key does the same thing.

- Arrow keys: neighbouring element in that direction. The edge is announced when there is nothing more.
- Space, or NVDA+Enter: left click, then stop exploring. If the element does not seem clickable, NVDA says so; pressing twice quickly clicks anyway.
- Enter, or NVDA+numpad Plus: right click, then stop exploring.
- A letter or a digit: next element whose name starts with it. Shift+letter: previous element. Accents are ignored.
- F7: list of all elements, area by area (for example the sidebar, then the text), with a filter. From there, you can go to an element or click it.
- Control+Down Arrow: leave the window to explore the rest of the screen (taskbar, desktop, other visible windows). NVDA announces the window you enter.
- Control+Up Arrow: return to the starting window, where you left it.
- Page Down and Page Up: next or previous element, in reading order. No element is missed this way.
- Home and End: first and last element.
- F5: scan the window again.
- Shift+F5: add the text found by Windows text recognition.
- Escape: stop exploring.

## Laptops without a numeric keypad

- No numeric keypad is needed: NVDA+Shift+Enter starts exploring, Space left-clicks and Enter right-clicks.
- The NVDA key is Insert or, if you selected it in NVDA's Keyboard settings, Caps Lock.
- On many laptops, F5 and F7 also require the Fn key, and Home, End, Page Down and Page Up are obtained with Fn and an arrow key.

## Exploring around the window

Exploring around does not change the active window: if you stop with Escape, you are back in the starting window. Windows that are completely covered are not offered.

## Very poorly accessible applications

When the application provides fewer than five named elements, Windows text recognition starts automatically. The text found becomes clickable elements, or is used to name unlabeled buttons.

It does not work while the screen curtain is on, and does not recognize icons without text.

## Updates

Once a day, the add-on asks GitHub whether a newer version exists and offers to install it. Nothing is installed without your consent. To check yourself: NVDA menu, Tools, "ScreenExplorer: check for updates".

If you installed the add-on from the NVDA Add-on Store, the store updates it: this check and this menu item are absent.

## Good to know

- While exploring, letters no longer type and arrow keys no longer move the cursor in text fields: stop exploring before editing text.
- When a menu is open, the arrow keys work normally in it.

## License

Copyright (C) 2026 Exatropic. This add-on is free software, distributed under the GNU General Public License (GPL), version 2, without any warranty. The full text is in the COPYING.txt file.

## Source code

The source code is in the `addon` folder. `python build.py` compiles the translations and creates the `.nvda-addon` file.

To translate the add-on, copy `addon/locale/fr` and `addon/doc/fr` under your language code and translate `nvda.po`, `manifest.ini` and `readme.html`.
