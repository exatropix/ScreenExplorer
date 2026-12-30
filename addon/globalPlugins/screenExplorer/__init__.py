# Copyright (C) 2026 Exatropic
# This file is covered by the GNU General Public License, version 2.
# See the file COPYING.txt for more details.

# Explorateur d'écran (ScreenExplorer) : extension pour NVDA.
# Déplace un curseur d'un élément visible à l'autre, et clique sur l'élément courant.

import ctypes
import time
from ctypes import wintypes

import addonHandler
import api
import controlTypes
import core
import globalPluginHandler
import globalVars
import gui
import inputCore
import mouseHandler
import queueHandler
import screenBitmap
import speech
import ui
import winUser
import wx
from logHandler import log
from NVDAObjects.window import Window
from scriptHandler import getLastScriptRepeatCount, script

from .navigation import (
	DOWN,
	LEFT,
	RIGHT,
	UP,
	Element,
	ScreenMap,
	clip,
	mergeOcr,
	removeRedundant,
	splitOcrLine,
)
from .names import NAME
from .updater import Updater, fromStore

addonHandler.initTranslation()

CATEGORY = NAME

#: L'analyse est découpée en tranches pour que NVDA reste réactif.
SLICE_SECONDS = 0.05
MAX_SECONDS = 10
MAX_OBJECTS = 4000
#: Dans une longue liste, on cesse de chercher après autant d'éléments hors écran.
MAX_HIDDEN_SIBLINGS = 40
#: En dessous de ce nombre d'éléments nommés, l'OCR est lancé automatiquement.
OCR_THRESHOLD = 5


def _roles(*names):
	return frozenset(getattr(controlTypes.Role, n) for n in names if hasattr(controlTypes.Role, n))


INTERACTIVE_ROLES = _roles(
	"BUTTON", "CHECKBOX", "RADIOBUTTON", "LINK", "MENUITEM", "CHECKMENUITEM", "RADIOMENUITEM",
	"LISTITEM", "TREEVIEWITEM", "TAB", "COMBOBOX", "EDITABLETEXT", "PASSWORDEDIT", "SLIDER",
	"SPINBUTTON", "TOGGLEBUTTON", "SPLITBUTTON", "MENUBUTTON", "DROPDOWNBUTTON", "TABLECELL",
	"DATAITEM", "SWITCH", "ICON", "HEADERITEM", "TABLECOLUMNHEADER", "TABLEROWHEADER", "HOTKEYFIELD",
)  # fmt: skip
CONTENT_ROLES = _roles("STATICTEXT", "GRAPHIC", "PROGRESSBAR", "TERMINAL")
#: Présents même sans nom : ce ne sont jamais des zones vides.
UNNAMED_ROLES = INTERACTIVE_ROLES | _roles("GRAPHIC", "PROGRESSBAR", "TERMINAL")
MENU_ROLES = _roles("MENU", "POPUPMENU", "MENUITEM", "CHECKMENUITEM", "RADIOMENUITEM")

_user32 = ctypes.WinDLL("user32")
_user32.WindowFromPoint.argtypes = [wintypes.POINT]
_user32.WindowFromPoint.restype = wintypes.HWND
_user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
_user32.GetAncestor.restype = wintypes.HWND
_user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
_user32.IsIconic.argtypes = [wintypes.HWND]
_WndEnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_user32.EnumWindows.argtypes = [_WndEnumProc, wintypes.LPARAM]
_dwmapi = ctypes.WinDLL("dwmapi")
_dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
GA_ROOT = 2
DWMWA_CLOAKED = 14
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79

#: Fenêtres de Windows dont le titre est vide ou peu parlant.
WINDOW_NAMES = {
	"Shell_TrayWnd": _("Taskbar"),
	"Shell_SecondaryTrayWnd": _("Secondary taskbar"),
	"Progman": _("Desktop"),
	"WorkerW": _("Desktop"),
}


def _get(obj, name, default=None):
	"""Lit une propriété sans jamais échouer : les applis peu accessibles renvoient souvent des erreurs."""
	try:
		value = getattr(obj, name)
	except Exception:
		return default
	return default if value is None else value


def _rectOf(obj):
	location = _get(obj, "location")
	if not location:
		return None
	left, top, width, height = location
	return left, top, left + width, top + height


def _processOf(hwnd):
	return winUser.getWindowThreadProcessID(hwnd)[0]


def _rootAt(x, y):
	"""Fenêtre principale réellement visible à ce point, ou 0."""
	hwnd = _user32.WindowFromPoint(wintypes.POINT(x, y))
	return (_user32.GetAncestor(hwnd, GA_ROOT) or 0) if hwnd else 0


def _windowRect(hwnd):
	rect = wintypes.RECT()
	if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
		return None
	return rect.left, rect.top, rect.right, rect.bottom


def _windowName(hwnd):
	return WINDOW_NAMES.get(winUser.getClassName(hwnd)) or winUser.getWindowText(hwnd) or _("Untitled window")


def _wholeScreen():
	"""Rectangle couvrant tous les écrans."""
	left, top = _user32.GetSystemMetrics(SM_XVIRTUALSCREEN), _user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
	width, height = _user32.GetSystemMetrics(SM_CXVIRTUALSCREEN), _user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
	return left, top, left + width, top + height


def _showsSomewhere(hwnd, rect):
	"""Vrai si une partie de la fenêtre n'est pas recouverte par une autre."""
	steps = 12
	return any(
		_rootAt(
			rect[0] + (rect[2] - rect[0]) * (2 * i + 1) // (2 * steps),
			rect[1] + (rect[3] - rect[1]) * (2 * j + 1) // (2 * steps),
		)
		== hwnd
		for i in range(steps)
		for j in range(steps)
	)


def _otherWindows(excluded, screen):
	"""Liste (fenêtre, rectangle) des fenêtres visibles à l'écran, sauf excluded."""
	handles = []

	@_WndEnumProc
	def collect(hwnd, _):
		handles.append(hwnd)
		return True

	_user32.EnumWindows(collect, 0)
	result = []
	for hwnd in handles:
		if hwnd == excluded or not winUser.isWindowVisible(hwnd) or _user32.IsIconic(hwnd):
			continue
		cloaked = wintypes.DWORD()
		_dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
		rect = _windowRect(hwnd)
		rect = clip(rect, screen) if rect else None
		if not cloaked.value and rect and _showsSomewhere(hwnd, rect):
			result.append((hwnd, rect))
	return result


def _scanOthers(excluded, screen, found):
	"""Générateur : parcourt toutes les fenêtres visibles, sauf excluded."""
	for number, (hwnd, rect) in enumerate(_otherWindows(excluded, screen)):
		try:
			root = Window(windowHandle=hwnd)
		except Exception:
			log.debugWarning("ScreenExplorer: unreadable window", exc_info=True)
			continue
		if root:
			yield from _scan(root, rect, found, hwnd, (number,))


def _makeElement(obj, rect, hasContent, window):
	"""Crée l'élément correspondant à obj, ou None si c'est du vide ou un simple conteneur."""
	role = _get(obj, "role")
	states = _get(obj, "states", frozenset())
	text = _get(obj, "name", "")
	if not isinstance(text, str):
		text = ""
	text = text.strip()
	if not text and role not in INTERACTIVE_ROLES:
		value = _get(obj, "value", "")
		text = value.strip() if isinstance(value, str) else ""
	interactive = role in INTERACTIVE_ROLES
	if not interactive:
		if hasContent and role not in CONTENT_ROLES and not (text and controlTypes.State.CLICKABLE in states):
			return None
		if not text and role not in UNNAMED_ROLES and controlTypes.State.CLICKABLE not in states:
			return None
	clickable = controlTypes.State.UNAVAILABLE not in states and (
		interactive
		or controlTypes.State.CLICKABLE in states
		or controlTypes.State.LINKED in states
		or controlTypes.State.FOCUSABLE in states
	)
	return Element(rect, text, obj, clickable, interactive, window=window, role=role)


def _scan(root, bounds, found, window, path=()):
	"""Générateur : parcourt les objets visibles sous root et remplit found.

	Rend la main après chaque objet, pour que l'appelant puisse étaler le travail.
	"""
	# Chaque niveau : [objet, rectangle, prochain enfant, nb d'éléments avant lui, voisins cachés, chemin]
	count = 0
	stack = [[root, None, _get(root, "firstChild"), 0, 0, path]]
	while stack:
		level = stack[-1]
		child = level[2]
		if child is None or level[4] > MAX_HIDDEN_SIBLINGS:
			stack.pop()
			if stack and level[1]:
				element = _makeElement(level[0], level[1], len(found) > level[3], window)
				if element:
					element.path = level[5]
					found.append(element)
			continue
		yield
		count += 1
		level[2] = _get(child, "next")
		rect = _rectOf(child)
		visible = clip(rect, bounds) if rect else None
		states = _get(child, "states", frozenset())
		hasSize = rect and rect[2] > rect[0] and rect[3] > rect[1]
		if (
			controlTypes.State.INVISIBLE in states
			or controlTypes.State.OFFSCREEN in states
			or (hasSize and not visible)
		):
			level[4] += 1
			continue
		level[4] = 0
		if len(stack) < 80:
			stack.append([child, visible, _get(child, "firstChild"), len(found), 0, level[5] + (count,)])


def _typedCharacter(gesture):
	"""(lettre ou chiffre, Maj enfoncée) si la touche en tape un, sinon (None, False).

	On se fie au code de la touche : sur un clavier AZERTY, les chiffres demandent Maj.
	"""
	code = getattr(gesture, "vkCode", None)
	if code is None:
		return None, False
	for identifier in gesture.normalizedIdentifiers:
		if identifier.startswith("kb:"):
			keys = identifier[3:].split("+")
			break
	else:
		return None, False
	shift = "shift" in keys
	if len(keys) != 1 + shift:
		return None, False  # une autre touche de contrôle est enfoncée
	if 0x41 <= code <= 0x5A:
		return chr(code).lower(), shift
	if 0x30 <= code <= 0x39:
		return chr(code), False
	if 0x60 <= code <= 0x69:  # pavé numérique verrouillé
		return chr(code - 0x30), False
	return None, False


def _describe(element, withWindow):
	"""Ligne de la liste pour cet élément."""
	parts = [element.text or _("unlabeled")]
	role = getattr(element.role, "displayString", "")
	if role:
		parts.append(role)
	if withWindow and element.window:
		parts.append(_windowName(element.window))
	return ", ".join(" ".join(p.split()) for p in parts)


class _Plugin(globalPluginHandler.GlobalPlugin):
	scriptCategory = CATEGORY

	#: Touches actives seulement pendant l'exploration.
	LAYER = {
		"kb:leftArrow": "moveLeft",
		"kb:rightArrow": "moveRight",
		"kb:upArrow": "moveUp",
		"kb:downArrow": "moveDown",
		"kb:pageUp": "previousElement",
		"kb:pageDown": "nextElement",
		"kb:home": "firstElement",
		"kb:end": "lastElement",
		"kb:NVDA+numpadEnter": "click",
		"kb:NVDA+enter": "click",
		"kb:space": "click",
		"kb:enter": "rightClick",
		"kb:numpadEnter": "rightClick",
		"kb:f7": "showList",
		"kb:NVDA+f7": "showList",
		"kb:NVDA+numpadPlus": "rightClick",
		"kb:control+downArrow": "exploreAround",
		"kb:control+upArrow": "exploreWindow",
		"kb:f5": "refresh",
		"kb:shift+f5": "recognizeText",
		"kb:escape": "leave",
	}

	def __init__(self):
		super().__init__()
		self._listOpen = False
		self._layer = {inputCore.normalizeGestureIdentifier(k): v for k, v in self.LAYER.items()}
		self._active = False
		self._lastClick = None  # (fenêtre, élément) du dernier clic
		self._reset()
		self._updater = None
		try:
			# Installée depuis l'Add-on Store, l'extension est mise à jour par le Store.
			if not fromStore():
				self._updater = Updater()
		except Exception:
			# L'exploration doit fonctionner même sans mises à jour.
			log.exception("ScreenExplorer: updates unavailable")

	def _reset(self):
		self._hwnd = None
		self._process = None
		self._map = ScreenMap([])
		self._index = None
		self._anchor = (None, None)  # (axe, coordonnée) conservée d'un déplacement à l'autre
		self._scanId = getattr(self, "_scanId", 0) + 1  # annule toute analyse en cours
		self._scanning = False
		self._ocrWanted = False
		self._recognizer = None
		self._resume = None
		self._outside = False  # vrai pendant l'exploration du reste de l'écran
		self._inside = None  # élément où l'on était dans la fenêtre avant d'en sortir
		self._spokenWindow = None

	def terminate(self):
		if self._updater:
			self._updater.close()
		self._active = False
		self._reset()
		super().terminate()

	# --- Touches ---

	def getScript(self, gesture):
		found = super().getScript(gesture)
		if found or not self._active or self._listOpen:
			return found
		name = None
		for identifier in gesture.normalizedIdentifiers:
			name = self._layer.get(identifier)
			if name:
				break
		if not name and _typedCharacter(gesture)[0]:
			name = "typeInitial"
		# Un menu ouvert se parcourt très bien avec ses propres touches.
		if not name or _get(api.getFocusObject(), "role") in MENU_ROLES:
			return None
		return getattr(self, "script_" + name)

	@script(
		description=_("Turns screen exploration with the arrow keys on or off"),
		gestures=["kb:NVDA+shift+numpadEnter", "kb:NVDA+shift+enter"],
	)
	def script_toggle(self, gesture):
		if self._active:
			self.script_leave(gesture)
			return
		self._reset()
		self._active = True
		if self._lastClick and self._lastClick[0] == winUser.getForegroundWindow():
			self._resume = self._lastClick[1]
		ui.message(_("Screen exploration, scanning"))
		self._startScan(announce=True)

	def script_leave(self, gesture):
		message = _("Exploration off")
		if self._outside:
			# Le focus n'a jamais quitté la fenêtre de départ : il suffit d'y ramener NVDA.
			message = _("Exploration off, back in {window}").format(window=_windowName(self._hwnd))
			focus = api.getFocusObject()
			if focus:
				api.setNavigatorObject(focus)
		self._leave(message)

	def _leave(self, message):
		self._active = False
		self._reset()
		ui.message(message)

	def script_refresh(self, gesture):
		ui.message(_("Scanning"))
		self._startScan(announce=True)

	def script_recognizeText(self, gesture):
		self._ocrWanted = True
		ui.message(_("Recognizing text"))
		self._startScan(announce=True)

	# --- Passage entre la fenêtre et le reste de l'écran ---

	def script_exploreAround(self, gesture):
		if self._outside:
			ui.message(_("Already outside the window"))
			return
		self._inside = self._current()
		self._outside = True
		self._changeArea(self._inside, _("Rest of the screen, scanning"))

	def script_exploreWindow(self, gesture):
		if not self._outside:
			ui.message(_("Already in the window"))
			return
		self._outside = False
		self._changeArea(self._inside, _("Back in {window}").format(window=_windowName(self._hwnd)))

	def _changeArea(self, start, message):
		self._map = ScreenMap([])
		self._index = None
		self._anchor = (None, None)
		self._ocrWanted = False
		self._spokenWindow = None
		self._resume = start
		ui.message(message)
		self._startScan(announce=True)

	# --- Analyse de la fenêtre ---

	def _startScan(self, announce):
		self._scanId += 1
		self._scanning = True
		hwnd = winUser.getForegroundWindow()
		if hwnd != self._hwnd:
			self._hwnd = hwnd
			self._process = _processOf(hwnd)
			self._map = ScreenMap([])
			self._index = None
			self._outside = False
		found = []
		if self._outside:
			bounds = _wholeScreen()
			work = _scanOthers(hwnd, bounds, found)
			self._continueScan(self._scanId, work, found, bounds, announce, 0, time.monotonic())
			return
		root = api.getForegroundObject()
		bounds = _rectOf(root) if root else None
		if not bounds:
			self._scanning = False
			ui.message(_("Window not found"))
			return
		work = _scan(root, bounds, found, hwnd)
		self._continueScan(self._scanId, work, found, bounds, announce, 0, time.monotonic())

	def _continueScan(self, scanId, work, found, bounds, announce, count, started):
		if scanId != self._scanId:
			return
		sliceEnd = time.monotonic() + SLICE_SECONDS
		done = False
		try:
			while time.monotonic() < sliceEnd:
				next(work)
				count += 1
		except StopIteration:
			done = True
		except Exception:
			log.exception("ScreenExplorer: scan interrupted")
			done = True
		if not done and (count >= MAX_OBJECTS or time.monotonic() - started > MAX_SECONDS):
			log.debugWarning(f"ScreenExplorer: scan limited to {count} objects")
			done = True
		if not done:
			core.callLater(
				10, self._continueScan, scanId, work, found, bounds, announce, count, started
			)
			return
		if self._outside:
			# Les fenêtres se recouvrent : on ne garde que ce qui se voit vraiment.
			found = [e for e in found if _rootAt(*e.center) == e.window]
		elements = removeRedundant(found)
		named = sum(1 for e in elements if e.text)
		tooPoor = named < OCR_THRESHOLD and not self._outside
		if (self._ocrWanted or tooPoor) and self._startOcr(scanId, elements, bounds, announce):
			return
		self._finishScan(scanId, elements, announce)

	def _startOcr(self, scanId, elements, bounds, announce):
		"""Lance la reconnaissance de texte de Windows. Renvoie False si elle est impossible."""
		try:
			import screenCurtain

			curtain = screenCurtain.screenCurtain
			if curtain is not None and curtain.enabled:
				if announce:
					ui.message(_("Screen curtain is on, text recognition is not possible"))
				return False
		except (ImportError, AttributeError):
			pass
		try:
			from contentRecog import RecogImageInfo, uwpOcr

			area = clip(bounds, _wholeScreen())
			if not area:
				return False
			left, top, right, bottom = area
			recognizer = uwpOcr.UwpOcr()
			info = RecogImageInfo.createFromRecognizer(left, top, right - left, bottom - top, recognizer)
			bitmap = screenBitmap.ScreenBitmap(info.recogWidth, info.recogHeight)
			pixels = bitmap.captureImage(left, top, right - left, bottom - top)

			def onResult(result):
				# Appelé depuis un autre fil d'exécution.
				queueHandler.queueFunction(
					queueHandler.eventQueue, self._onOcr, scanId, elements, info, result, announce
				)

			# À conserver : l'objet doit vivre jusqu'à la réponse.
			self._recognizer = recognizer
			recognizer.recognize(pixels, info, onResult)
		except Exception:
			log.exception("ScreenExplorer: text recognition failed to start")
			return False
		return True

	def _onOcr(self, scanId, elements, info, result, announce):
		if scanId != self._scanId:
			return
		self._recognizer = None
		if isinstance(result, Exception):
			log.error(f"ScreenExplorer: text recognition failed: {result}")
		else:
			texts = []
			for line in result.data:
				words = []
				for word in line:
					x, y = info.convertXToScreen(word["x"]), info.convertYToScreen(word["y"])
					width = info.convertWidthToScreen(word["width"])
					height = info.convertHeightToScreen(word["height"])
					words.append(((int(x), int(y), int(x + width), int(y + height)), word["text"]))
				texts.extend(splitOcrLine(words))
			if self._outside:
				texts = [t for t in texts if _rootAt(*Element(*t).center) not in (0, self._hwnd)]
			elements = mergeOcr(elements, texts)
			for element in elements:
				if element.window is None:
					element.window = _rootAt(*element.center) if self._outside else self._hwnd
		self._finishScan(scanId, elements, announce)

	def _finishScan(self, scanId, elements, announce):
		if scanId != self._scanId:
			return
		self._scanning = False
		previous = self._current() or self._resume
		self._map = ScreenMap(elements)
		if not elements:
			self._index = None
			if announce:
				ui.message(
					_("Nothing else is visible on the screen, press control+up arrow to go back")
					if self._outside
					else _("No elements found")
				)
			return
		if previous:
			self._index = self._map.nearest(previous.rect, previous.text)
		else:
			self._index = 0
			focusRect = _rectOf(api.getFocusObject())
			for i, element in enumerate(self._map.elements):
				if element.rect == focusRect:
					self._index = i
					break
		if announce:
			count = len(elements)
			ui.message(ngettext("{count} element", "{count} elements", count).format(count=count))
			self._report()

	# --- Déplacements ---

	def _current(self):
		if self._index is None or self._index >= len(self._map):
			return None
		return self._map.elements[self._index]

	def _ready(self):
		if self._current():
			return True
		ui.message(_("Scan in progress") if self._scanning else _("No elements, press F5 to scan again"))
		return False

	def _move(self, direction, edge):
		if not self._ready():
			return
		axis = "x" if direction in (UP, DOWN) else "y"
		if self._anchor[0] != axis:
			x, y = self._current().center
			self._anchor = (axis, x if axis == "x" else y)
		target = self._map.move(self._index, direction, self._anchor[1])
		if target is None:
			ui.message(edge)
			return
		self._goTo(target)

	def _goTo(self, index):
		self._index = index
		self._report()
		element = self._current()
		if element.obj is not None and not self._scanning:
			rect = _rectOf(element.obj)
			if not rect or not clip(rect, element.rect):
				# L'écran a changé depuis l'analyse : on la refait discrètement.
				core.callLater(50, self._rescanQuietly, self._scanId)

	def _jump(self, index, edge):
		if not self._ready():
			return
		self._anchor = (None, None)
		if not 0 <= index < len(self._map):
			ui.message(edge)
			return
		self._goTo(index)

	def _report(self):
		element = self._current()
		if self._outside and element.window != self._spokenWindow:
			self._spokenWindow = element.window
			ui.message(_windowName(element.window))
		if element.obj is None:
			ui.message(element.text)
			return
		api.setNavigatorObject(element.obj)
		try:
			speech.speakObject(element.obj, reason=controlTypes.OutputReason.FOCUS)
		except Exception:
			log.debugWarning("ScreenExplorer: unreadable object", exc_info=True)
			ui.message(element.text or _("Unreadable element"))
			return
		if not _get(element.obj, "name", ""):
			# Le texte vient de l'OCR ; sinon, l'identifiant interne donne souvent un indice.
			hint = element.text or _get(element.obj, "UIAAutomationId", "")
			ui.message(hint if isinstance(hint, str) and hint else _("unlabeled"))

	def script_moveLeft(self, gesture):
		self._move(LEFT, _("Left edge"))

	def script_moveRight(self, gesture):
		self._move(RIGHT, _("Right edge"))

	def script_moveUp(self, gesture):
		self._move(UP, _("Top"))

	def script_moveDown(self, gesture):
		self._move(DOWN, _("Bottom"))

	def script_previousElement(self, gesture):
		self._jump((self._index or 0) - 1, _("First element"))

	def script_nextElement(self, gesture):
		self._jump((self._index or 0) + 1, _("Last element"))

	def script_firstElement(self, gesture):
		self._jump(0, "")

	def script_lastElement(self, gesture):
		self._jump(len(self._map) - 1, "")

	def script_typeInitial(self, gesture):
		if not self._ready():
			return
		character, backwards = _typedCharacter(gesture)
		target = self._map.findInitial(self._index, character, backwards)
		if target is None:
			ui.message(_("No element starts with {character}").format(character=character))
			return
		self._jump(target, "")

	# --- Liste des éléments ---

	def script_showList(self, gesture):
		if self._scanning:
			ui.message(_("Scan in progress"))
		elif self._ready():
			self._listOpen = True
			wx.CallAfter(self._runList)

	def _runList(self):
		from .listDialog import ElementsDialog

		elements = list(self._map.elements)
		action = element = None
		try:
			labels = [_describe(e, self._outside) for e in elements]
			gui.mainFrame.prePopup()
			try:
				dialog = ElementsDialog(gui.mainFrame, _("{name}: element list").format(name=NAME), labels, self._index)
				dialog.ShowModal()
				action = dialog.action
				element = elements[dialog.choice] if action else None
				dialog.Destroy()
			finally:
				gui.mainFrame.postPopup()
		except Exception:
			log.exception("ScreenExplorer: could not show the list")
		self._returnFromList(action, element, 20)

	def _returnFromList(self, action, element, attempts):
		"""Attend que la fenêtre explorée soit revenue au premier plan, puis exécute le choix."""
		if self._active and winUser.getForegroundWindow() != self._hwnd:
			if attempts:
				if attempts in (20, 10):
					winUser.setForegroundWindow(self._hwnd)
				core.callLater(50, self._returnFromList, action, element, attempts - 1)
				return
			self._listOpen = False
			self._leave(_("Window not found, exploration off"))
			return
		self._listOpen = False
		if not self._active or not action:
			return
		self._index = self._map.elements.index(element)
		self._anchor = (None, None)
		if action == "leftClick":
			self._clickCurrent(mouseHandler.doPrimaryClick, _("Left click"))
		elif action == "rightClick":
			self._clickCurrent(mouseHandler.doSecondaryClick, _("Right click"))
		else:
			# NVDA annonce d'abord la fenêtre qui revient ; on parle juste après.
			core.callLater(300, self._reportIfActive)

	def _reportIfActive(self):
		if self._active and self._current():
			self._report()

	# --- Clic ---

	def script_click(self, gesture):
		if not self._ready():
			return
		element = self._current()
		if not element.clickable and getLastScriptRepeatCount() == 0:
			ui.message(_("Not clickable. Press twice to click anyway"))
			return
		self._clickCurrent(mouseHandler.doPrimaryClick, _("Left click"))

	def script_rightClick(self, gesture):
		if self._ready():
			self._clickCurrent(mouseHandler.doSecondaryClick, _("Right click"))

	def _clickCurrent(self, doClick, message):
		element = self._current()
		rect = element.rect
		if element.obj is not None:
			# La position a pu changer depuis l'analyse.
			window = _windowRect(element.window)
			now = _rectOf(element.obj)
			rect = clip(now, window) if now and window else None
		if not rect:
			ui.message(_("Element is gone, scanning"))
			self._startScan(announce=True)
			return
		x, y = (rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2
		if not self._belongsToWindow(element, x, y):
			ui.message(_("Element is covered by another window"))
			return
		# On quitte l'exploration avant de cliquer : l'application retrouve aussitôt ses touches,
		# et le prochain appel reprendra à cet endroit.
		self._lastClick = None if self._outside else (self._hwnd, element)
		self._leave(message)
		winUser.setCursorPos(x, y)
		doClick()

	def _belongsToWindow(self, element, x, y):
		"""Évite de cliquer dans une autre application affichée par-dessus."""
		root = _rootAt(x, y)
		if not root:
			return False
		return root == element.window or (not self._outside and _processOf(root) == self._process)

	def _rescanQuietly(self, scanId):
		# Rien à faire si une analyse plus récente a eu lieu entre-temps.
		if not self._active or self._listOpen or scanId != self._scanId:
			return
		if winUser.getForegroundWindow() != self._hwnd:
			self._checkWindow()
		else:
			self._startScan(announce=False)

	# --- Changement de fenêtre ---

	def event_foreground(self, obj, nextHandler):
		nextHandler()
		if self._active:
			core.callLater(300, self._checkWindow)

	def _checkWindow(self):
		if not self._active or self._listOpen:
			return
		hwnd = winUser.getForegroundWindow()
		if not hwnd or hwnd == self._hwnd:
			return
		if _processOf(hwnd) == self._process:
			self._startScan(announce=True)
		else:
			self._leave(_("Exploration off"))


# Rien sur les écrans sécurisés (connexion, contrôle de compte d'utilisateur).
GlobalPlugin = globalPluginHandler.GlobalPlugin if globalVars.appArgs.secure else _Plugin
