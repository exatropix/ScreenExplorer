"""Fait tourner l'extension avec une fausse application et des modules NVDA simulés.

controlTypes et baseObject sont ceux du vrai NVDA quand ils sont importables.
"""

import ast
import gettext
import hashlib
import io
import json
import os
import pathlib
import queue
import re
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "addon/globalPlugins"))
spoken, clicks, later, boxes = [], [], [], []
done = queue.Queue()


def module(name, **content):
	m = types.ModuleType(name)
	m.__dict__.update(content)
	sys.modules[name] = m
	return m


import builtins  # noqa: E402

builtins._ = builtins.pgettext = lambda *a: a[-1]
module("config", conf={})
import controlTypes  # noqa: E402  (le vrai)

Role, State = controlTypes.Role, controlTypes.State


class Obj:
	def __init__(self, role, name, rect, children=(), states=()):
		self.role, self.name, self.states, self.value = role, name, set(states), None
		left, top, right, bottom = rect
		self.location = (left, top, right - left, bottom - top)
		self.children, self.next = list(children), None
		for a, b in zip(self.children, self.children[1:]):
			a.next = b

	@property
	def firstChild(self):
		return self.children[0] if self.children else None


class Plugin:
	def __init__(self):
		pass

	def terminate(self):
		pass

	def getScript(self, gesture):
		return None


world = types.SimpleNamespace(root=None, focus=None, hwnd=1, repeat=0, ocr=None, curtain=False, classes={}, windows={}, answer=0)
module("api", getForegroundObject=lambda: world.root, getFocusObject=lambda: world.focus,
	getDesktopObject=lambda: Obj(Role.PANE, "", (0, 0, 1920, 1080)), setNavigatorObject=lambda o: None)  # fmt: skip
module("core", callLater=lambda ms, f, *a: later.append((f, a)))
module("globalPluginHandler", GlobalPlugin=Plugin)
module("globalVars", appArgs=types.SimpleNamespace(secure=False))
module("inputCore", normalizeGestureIdentifier=str.lower)
module("mouseHandler", doPrimaryClick=lambda: clicks.append(world.pos), doSecondaryClick=lambda: clicks.append(("droit", *world.pos)))
module("queueHandler", eventQueue=None, queueFunction=lambda q, f, *a: later.append((f, a)))
module("screenBitmap", ScreenBitmap=lambda w, h: types.SimpleNamespace(captureImage=lambda *a: None))
module("speech", speakObject=lambda o, reason: spoken.append(o.name or o.role.name))
module("ui", message=spoken.append)
module("winUser", getForegroundWindow=lambda: world.hwnd, setCursorPos=lambda x, y: setattr(world, "pos", (x, y)),
	getClassName=lambda h: world.classes.get(h, ""), getWindowText=lambda h: f"Appli {h}", isWindowVisible=lambda h: True, setForegroundWindow=lambda h: setattr(world, "hwnd", h),
	getWindowThreadProcessID=lambda h: (h // 10, 0))  # fmt: skip
module("logHandler", log=mock.Mock(exception=mock.Mock(side_effect=lambda *a: (_ for _ in ()).throw(sys.exc_info()[1]))))
module("scriptHandler", getLastScriptRepeatCount=lambda: world.repeat, script=lambda **k: lambda f: f)
module("screenCurtain", screenCurtain=types.SimpleNamespace(enabled=False))


class Info:
	recogWidth = recogHeight = 10
	createFromRecognizer = classmethod(lambda cls, *a: cls())
	convertXToScreen = convertYToScreen = convertWidthToScreen = convertHeightToScreen = lambda self, v: v


class Ocr:
	def recognize(self, pixels, info, onResult):
		onResult(types.SimpleNamespace(data=world.ocr))


module("contentRecog", RecogImageInfo=Info, uwpOcr=types.SimpleNamespace(UwpOcr=Ocr))

module("languageHandler", getLanguage=lambda: "fr_FR")
module("NVDAObjects")
module("NVDAObjects.window", Window=lambda windowHandle: world.windows[windowHandle])
module("wx", ID_ANY=-1, EVT_MENU=1, YES_NO=2, YES=4, OK=8, ICON_ERROR=16, ICON_QUESTION=32, ICON_INFORMATION=64,
	CallAfter=lambda f, *a: done.put((f, a)))  # fmt: skip
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import build  # noqa: E402

FRENCH = build.readPo(pathlib.Path(__file__).parents[1] / "addon/locale/fr/LC_MESSAGES/nvda.po")
translations = gettext.GNUTranslations(io.BytesIO(build.compileMo(FRENCH)))


def initTranslation():
	"""Comme NVDA : installe la traduction dans le module appelant."""
	sys._getframe(1).f_globals.update(_=translations.gettext, ngettext=translations.ngettext)


addon = types.SimpleNamespace(manifest={"version": "1.1.0"}, _addonStoreData=None)
module("addonHandler", getCodeAddon=lambda: addon, initTranslation=initTranslation)
module("gui", mainFrame=mock.MagicMock(), messageBox=lambda text, *a: (boxes.append(text), world.answer)[1])
module("NVDAState", WritePaths=types.SimpleNamespace(configDir=tempfile.mkdtemp()), shouldWriteToDisk=lambda: True)

import screenExplorer  # noqa: E402
from screenExplorer import updater  # noqa: E402


def flush():
	while later:
		f, a = later.pop(0)
		f(*a)


class PluginTest(unittest.TestCase):
	def setUp(self):
		spoken.clear(), clicks.clear(), later.clear()
		names = ["Ouvrir", "Fermer", "Aide", "Options"]
		buttons = [Obj(Role.BUTTON, n, (i * 100, 10, i * 100 + 80, 40), [Obj(Role.STATICTEXT, n, (i * 100 + 5, 15, i * 100 + 70, 35))]) for i, n in enumerate(names)]  # fmt: skip
		self.label = Obj(Role.STATICTEXT, "Bienvenue", (0, 100, 200, 120))
		self.blank = Obj(Role.BUTTON, None, (0, 200, 80, 230))
		hidden = Obj(Role.BUTTON, "Caché", (0, 300, 80, 330), states=[State.INVISIBLE])
		outside = Obj(Role.BUTTON, "Dehors", (5000, 300, 5080, 330))
		empty = Obj(Role.PANE, None, (400, 300, 700, 500))
		pane = Obj(Role.PANE, "Barre", (0, 0, 800, 50), buttons)
		world.root = Obj(Role.WINDOW, "Appli", (0, 0, 800, 600), [pane, self.label, self.blank, hidden, outside, empty])
		world.focus, world.hwnd, world.repeat, world.ocr = world.root, 11, 0, []
		self.p = screenExplorer.GlobalPlugin()
		later.clear()  # vérification automatique des mises à jour
		# Barre des tâches en bas de l'écran, une fenêtre à droite, l'appli par-dessus.
		start = Obj(Role.BUTTON, "Démarrer", (0, 700, 50, 740))
		clock = Obj(Role.BUTTON, "Horloge", (900, 700, 1000, 740))
		covered = Obj(Role.BUTTON, "Recouvert", (700, 100, 780, 130))
		seen = Obj(Role.BUTTON, "Autre", (850, 100, 950, 130))
		world.windows = {
			500: Obj(Role.PANE, "", (0, 700, 1000, 740), [start, clock]),
			600: Obj(Role.WINDOW, "", (600, 50, 1000, 600), [covered, seen]),
		}
		world.classes = {500: "Shell_TrayWnd"}
		self.rects = {500: (0, 700, 1000, 740), 600: (600, 50, 1000, 600), 11: (0, 0, 800, 600), 12: (0, 0, 800, 600)}

		def rootAt(x, y):
			for h in (world.hwnd, 500, 600):
				r = self.rects.get(h, (0, 0, 0, 0))
				if r[0] <= x < r[2] and r[1] <= y < r[3]:
					return h
			return 0

		for name, fake in (
			("_rootAt", rootAt),
			("_windowRect", self.rects.get),
			("_wholeScreen", lambda: (0, 0, 1000, 740)),
			("_otherWindows", lambda excluded, screen: [(h, self.rects[h]) for h in (500, 600)]),
		):
			patch = mock.patch.object(screenExplorer, name, fake)
			patch.start()
			self.addCleanup(patch.stop)

	def press(self, key, code=None):
		spoken.clear()
		gesture = types.SimpleNamespace(normalizedIdentifiers=[("kb:" + key).lower()], vkCode=code)
		f = self.p.getScript(gesture)
		if f is None:
			return None
		f(gesture)
		return list(spoken)

	def start(self):
		self.p.script_toggle(None)
		flush()

	def test_arrows_are_free_when_inactive(self):
		self.assertIsNone(self.press("downArrow"))
		self.start()
		self.assertIsNotNone(self.press("downArrow"))
		self.press("escape")
		self.assertIsNone(self.press("downArrow"))

	def test_walk(self):
		self.start()
		self.assertEqual([e.text for e in self.p._map.elements], ["Ouvrir", "Fermer", "Aide", "Options", "Bienvenue", ""])
		self.assertEqual(spoken[-2:], ["6 éléments", "Ouvrir"])
		self.assertEqual(self.press("rightArrow"), ["Fermer"])
		self.assertEqual(self.press("downArrow"), ["Bienvenue"])
		self.assertEqual(self.press("downArrow"), ["BUTTON", "sans étiquette"])
		self.assertEqual(self.press("downArrow"), ["Bas"])

	def test_click(self):
		self.start()
		self.press("rightArrow")
		self.press("NVDA+numpadEnter")
		self.assertEqual(clicks, [(140, 25)])
		self.assertEqual(spoken, ["Clic"])
		flush()
		self.assertFalse(self.p._active)
		self.assertIsNone(self.press("downArrow"))
		self.assertIsNone(self.press("NVDA+numpadEnter"))
		self.start()  # reprend à l'endroit du clic
		self.assertEqual(spoken[-1], "Fermer")
		self.press("downArrow")
		self.assertIn("Non cliquable", self.press("NVDA+numpadEnter")[0])
		self.assertEqual(len(clicks), 1)
		self.assertTrue(self.p._active)
		world.repeat = 1
		self.press("NVDA+numpadEnter")
		self.assertEqual(clicks[-1], (100, 110))
		self.assertFalse(self.p._active)
		world.hwnd = 12  # autre fenêtre : on repart du début
		self.start()
		self.assertEqual(spoken[-1], "Ouvrir")

	def test_ocr_fallback(self):
		word = lambda t, x, y: dict(x=x, y=y, width=40, height=12, text=t)  # noqa: E731
		world.ocr = [[word("Jouer", 20, 210)], [word("Score", 500, 400)]]
		world.root = Obj(Role.WINDOW, "Jeu", (0, 0, 800, 600), [self.blank])
		self.start()
		self.assertEqual([e.text for e in self.p._map.elements], ["Jouer", "Score"])
		self.assertEqual(self.press("downArrow"), ["Score"])
		self.press("NVDA+numpadEnter")
		self.assertEqual(clicks, [(520, 406)])

	def test_window_changes(self):
		self.start()
		world.hwnd = 12  # même processus : boîte de dialogue
		self.p.event_foreground(None, lambda: None)
		flush()
		self.assertTrue(self.p._active)
		world.hwnd = 99  # autre application
		self.p.event_foreground(None, lambda: None)
		flush()
		self.assertFalse(self.p._active)

	def test_menu_keeps_its_arrows(self):
		self.start()
		world.focus = Obj(Role.MENUITEM, "Copier", (0, 0, 10, 10))
		self.assertIsNone(self.press("downArrow"))

	def test_vanished_element(self):
		self.start()
		self.p._current().obj.location = None
		self.press("NVDA+numpadEnter")
		self.assertEqual(clicks, [])

	def test_long_list_stops(self):
		rows = [Obj(Role.LISTITEM, str(i), (0, i * 20, 100, i * 20 + 18)) for i in range(3000)]
		world.root = Obj(Role.WINDOW, "", (0, 0, 800, 600), rows)
		self.start()
		self.assertEqual(len(self.p._map), 30)

	def test_right_click(self):
		self.start()
		self.press("downArrow")  # même un texte non cliquable accepte le clic droit
		self.assertEqual(self.press("NVDA+numpadPlus"), ["Clic droit"])
		self.assertEqual(clicks, [("droit", 100, 110)])
		self.assertFalse(self.p._active)

	def test_around_the_window(self):
		self.start()
		self.press("rightArrow")
		self.press("control+downArrow")
		flush()
		self.assertEqual({e.text for e in self.p._map.elements}, {"Démarrer", "Horloge", "Autre"})
		self.press("end")
		self.assertEqual(self.press("home"), ["Appli 600", "Autre"])
		self.assertEqual(self.press("downArrow"), ["Barre des tâches", "Horloge"])
		self.assertEqual(self.press("leftArrow"), ["Démarrer"])
		self.assertIn("Déjà", self.press("control+downArrow")[0])
		self.press("control+upArrow")
		flush()
		self.assertEqual(spoken[-1], "Fermer")
		self.assertIn("Déjà", self.press("control+upArrow")[0])

	def test_leaving_from_outside_returns_to_window(self):
		self.start()
		self.press("control+downArrow")
		flush()
		navigator = []
		with mock.patch.object(sys.modules["api"], "setNavigatorObject", navigator.append):
			self.assertEqual(self.press("escape"), ["Exploration désactivée, retour dans Appli 11"])
		self.assertEqual(navigator, [world.focus])
		self.assertFalse(self.p._active)

	def test_click_outside(self):
		self.start()
		self.press("control+downArrow")
		flush()
		self.press("end")
		self.press("NVDA+numpadEnter")
		self.assertEqual(clicks, [(950, 720)])
		self.assertIsNone(self.p._lastClick)

	def test_ocr_outside_ignores_the_window(self):
		word = lambda t, x, y: dict(x=x, y=y, width=40, height=12, text=t)  # noqa: E731
		self.start()
		self.press("control+downArrow")
		flush()
		world.ocr = [[word("Dedans", 100, 400)], [word("Météo", 500, 710)]]
		self.press("shift+f5")
		flush()
		texts = {e.text for e in self.p._map.elements}
		self.assertIn("Météo", texts)
		self.assertNotIn("Dedans", texts)

	# --- Mises à jour ---

	def release(self, tag, data=b"module", **changes):
		asset = dict(
			name=updater.FILE_NAME,
			browser_download_url=updater.DOWNLOAD_PREFIX + tag + "/" + updater.FILE_NAME,
			digest="sha256:" + hashlib.sha256(data).hexdigest(),
		)
		return {"tag_name": tag, "assets": [{**asset, **changes}]}

	def update(self, release, answer, manual=True, data=b"module"):
		boxes.clear()
		world.answer = answer
		opened = []
		read = lambda url, limit: json.dumps(release).encode() if url == updater.API_URL else data  # noqa: E731
		with mock.patch.object(updater, "_read", read), mock.patch.object(os, "startfile", opened.append):
			self.p._updater.check(manual)
			f, a = done.get(timeout=5)
			f(*a)
			if self.p._updater._busy:
				f, a = done.get(timeout=5)
				f(*a)
		return opened

	def test_versions(self):
		self.assertIsNone(updater.findUpdate(self.release("v1.1.0"), "1.1.0"))
		self.assertIsNone(updater.findUpdate(self.release("v1.0.9"), "1.1.0"))
		self.assertEqual(updater.findUpdate(self.release("v1.10.0"), "1.9.0")["version"], "1.10.0")
		self.assertIsNone(updater.findUpdate(self.release("test"), "1.1.0"))
		foreign = self.release("v2.0.0", browser_download_url="https://example.com/x.nvda-addon")
		self.assertIsNone(updater.findUpdate(foreign, "1.1.0"))
		self.assertIsNone(updater.findUpdate(self.release("v2.0.0", digest=None), "1.1.0"))

	def test_update_accepted_refused_and_damaged(self):
		opened = self.update(self.release("v1.2.0"), 4)
		self.assertEqual(len(opened), 1)
		self.assertEqual(pathlib.Path(opened[0]).read_bytes(), b"module")
		self.assertEqual(self.update(self.release("v1.2.0"), 4, data=b"abime"), [])
		self.assertIn("échoué", boxes[-1])
		self.assertEqual(self.update(self.release("v1.3.0"), 0), [])
		self.update(self.release("v1.3.0"), 4, manual=False)
		self.assertEqual(boxes, [])  # version refusée : plus proposée toute seule
		self.assertEqual(len(self.update(self.release("v1.3.0"), 4)), 1)  # mais oui sur demande
		self.update(self.release("v1.1.0"), 0)
		self.assertIn("déjà", boxes[0])

	def test_first_letter(self):
		self.assertIsNone(self.press("o", 0x4F))  # inactif : on peut écrire
		self.start()
		self.assertEqual(self.press("o", 0x4F), ["Options"])
		self.assertEqual(self.press("o", 0x4F), ["Ouvrir"])
		self.assertEqual(self.press("shift+o", 0x4F), ["Options"])
		self.assertIn("Aucun", self.press("z", 0x5A)[0])
		self.assertIsNone(self.press("control+o", 0x4F))
		self.assertIsNone(self.press("alt+shift+o", 0x4F))
		self.p._map.elements[2].text = "« Éteindre »"
		self.press("e", 0x45)
		self.assertEqual(self.p._index, 2)
		self.p._map.elements[1].text = "2 messages"
		self.press("shift+é", 0x32)  # chiffre 2 sur un clavier AZERTY
		self.assertEqual(self.p._index, 1)

	def test_space_and_enter(self):
		self.start()
		self.assertEqual(self.press("space"), ["Clic"])
		self.assertIsNone(self.press("space"))
		self.start()
		self.assertEqual(self.press("enter"), ["Clic droit"])
		self.assertEqual(clicks, [(40, 25), ("droit", 40, 25)])

	def chooseInList(self, action, choice):
		"""Ouvre la liste, simule la perte du premier plan et le choix, puis revient."""
		seen = {}

		class Dialog:
			def __init__(self, parent, title, labels, selected):
				seen.update(title=title, labels=labels, selected=selected)
				self.action, self.choice = action, choice

			def ShowModal(dialog):
				world.hwnd = 990  # fenêtre de NVDA
				self.p.event_foreground(None, lambda: None)
				self.assertIsNone(self.p.getScript(types.SimpleNamespace(normalizedIdentifiers=["kb:downarrow"])))
				flush()

			def Destroy(self):
				pass

		module("screenExplorer.listDialog", ElementsDialog=Dialog)
		self.press("f7")
		f, a = done.get(timeout=5)
		f(*a)
		flush()
		return seen

	def test_list(self):
		self.start()
		seen = self.chooseInList("go", 4)
		self.assertEqual(seen["labels"][0], "Ouvrir, " + Role.BUTTON.displayString)
		self.assertIn("sans étiquette", seen["labels"][5])
		self.assertEqual(seen["title"], "Explorateur d'écran : liste des éléments")
		self.assertTrue(self.p._active)
		self.assertEqual(world.hwnd, 11)
		self.assertEqual(spoken, ["Bienvenue"])
		self.assertEqual(self.chooseInList(None, None)["selected"], 4)  # Fermer
		self.assertTrue(self.p._active)
		self.assertEqual(self.p._index, 4)
		self.chooseInList("rightClick", 1)
		self.assertEqual(clicks, [("droit", 140, 25)])
		self.assertFalse(self.p._active)

	def test_areas_are_not_mixed(self):
		"""Barre latérale et conversation côte à côte, sous un bandeau commun."""
		side = [Obj(Role.BUTTON, f"S{i}", (0, 60 + i * 40, 200, 90 + i * 40)) for i in range(4)]
		main = [Obj(Role.STATICTEXT, f"T{i}", (220, 65 + i * 40, 800, 85 + i * 40)) for i in range(4)]
		top = [Obj(Role.BUTTON, f"B{i}", (i * 100, 0, i * 100 + 80, 40)) for i in range(2)]
		panes = [Obj(Role.PANE, None, (220, 50, 800, 600), main), Obj(Role.PANE, None, (0, 50, 200, 600), side), Obj(Role.PANE, None, (0, 0, 800, 40), top)]
		world.root = Obj(Role.WINDOW, "Appli", (0, 0, 800, 600), panes)
		self.start()
		self.assertEqual([e.text for e in self.p._map.elements], "B0 B1 S0 S1 S2 S3 T0 T1 T2 T3".split())
		self.press("home")
		for _ in range(2):
			self.press("pageDown")
		self.assertEqual(self.press("rightArrow"), ["T0"])  # les flèches suivent toujours l'écran

	def test_old_addon_is_removed(self):
		sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "addon"))
		import installTasks

		items = []
		for name, pending in (("ecranFleches", False), ("screenExplorer", False), ("VLC", False)):
			item = mock.Mock(isPendingRemove=pending)
			item.name = name
			items.append(item)
		with mock.patch.object(sys.modules["addonHandler"], "getAvailableAddons", lambda: iter(items), create=True):
			installTasks.onInstall()
		self.assertEqual([i.requestRemove.called for i in items], [True, False, False])

	def test_store_handles_its_own_updates(self):
		with mock.patch.object(addon, "_addonStoreData", object()):
			self.assertIsNone(screenExplorer.GlobalPlugin()._updater)
		self.assertIsNotNone(screenExplorer.GlobalPlugin()._updater)

	def test_everything_is_translated(self):
		"""Chaque texte du code est dans le .po et inversement, avec les mêmes variables."""
		used = set()
		for path in (pathlib.Path(__file__).parents[1] / "addon/globalPlugins").rglob("*.py"):
			tree = ast.parse(path.read_text(encoding="utf-8"))
			docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef)) and isinstance(n.body[0], ast.Expr)}
			for node in ast.walk(tree):
				if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("_", "ngettext"):
					texts = [a.value for a in node.args if isinstance(a, ast.Constant)]
					used.add("\0".join(texts))
				if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
					self.assertIsNone(re.search("[é è à ê ç É ù]".replace(" ", ""), node.value), f"{path.name} : {node.value}")
		self.assertEqual(used, set(FRENCH) - {""})
		for english, french in FRENCH.items():
			if english:
				variables = lambda text: set(re.findall(r"{\w+}", text))  # noqa: E731
				self.assertEqual(variables(english), variables(french), english)
				self.assertEqual("&" in english, "&" in french, english)

	def test_all_roles_exist(self):
		for name in ("BUTTON", "MENUITEM", "LISTITEM", "TAB", "EDITABLETEXT", "TOGGLEBUTTON", "TABLECOLUMNHEADER", "SWITCH", "DATAITEM"):
			self.assertTrue(hasattr(Role, name), name)


if __name__ == "__main__":
	unittest.main()
