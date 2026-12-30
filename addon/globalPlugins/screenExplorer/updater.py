# Copyright (C) 2026 Exatropic
# This file is covered by the GNU General Public License, version 2.
# See the file COPYING.txt for more details.

# Explorateur d'écran : recherche de mises à jour sur GitHub.
# Rien n'est téléchargé ni installé sans l'accord de l'utilisateur.

import hashlib
import json
import os
import re
import tempfile
import threading
import time
import urllib.request

import addonHandler
import core
import gui
import NVDAState
import wx
from logHandler import log

from .names import NAME as TITLE

addonHandler.initTranslation()

# Ne pas changer le dépôt ni le nom du fichier : les versions déjà installées les vérifient.
REPOSITORY = "exatropix/ScreenExplorer"
API_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
DOWNLOAD_PREFIX = f"https://github.com/{REPOSITORY}/releases/download/"
FILE_NAME = "screenExplorer.nvda-addon"

DAY = 24 * 3600
FIRST_CHECK_DELAY = 30000  # ms après le démarrage de NVDA
MAX_SIZE = 20 * 1024 * 1024


def fromStore():
	"""Vrai si l'extension a été installée depuis l'Add-on Store."""
	return getattr(addonHandler.getCodeAddon(), "_addonStoreData", None) is not None


def parseVersion(text):
	"""« v1.10.2 » donne (1, 10, 2) ; None si ce n'est pas un numéro de version."""
	match = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", (text or "").strip())
	return tuple(int(n or 0) for n in match.groups()) if match else None


def findUpdate(release, current):
	"""Renvoie {version, url, sha256} si release est plus récente que current, sinon None."""
	new, old = parseVersion(release.get("tag_name")), parseVersion(current)
	if not new or not old or new <= old:
		return None
	for asset in release.get("assets", ()):
		url = asset.get("browser_download_url", "")
		digest = asset.get("digest") or ""
		if asset.get("name") == FILE_NAME and url.startswith(DOWNLOAD_PREFIX) and digest.startswith("sha256:"):
			return {"version": ".".join(map(str, new)), "url": url, "sha256": digest[7:].lower()}
	return None


def _read(url, limit):
	request = urllib.request.Request(url, headers={"User-Agent": "screenExplorer-NVDA"})
	with urllib.request.urlopen(request, timeout=20) as answer:
		data = answer.read(limit + 1)
	if len(data) > limit:
		raise ValueError("Response too large")
	return data


def download(update):
	"""Télécharge la mise à jour, vérifie son empreinte et renvoie le chemin du fichier."""
	data = _read(update["url"], MAX_SIZE)
	if hashlib.sha256(data).hexdigest() != update["sha256"]:
		raise ValueError("The downloaded file is damaged")
	path = os.path.join(tempfile.mkdtemp(prefix="screenExplorer-"), FILE_NAME)
	with open(path, "wb") as f:
		f.write(data)
	return path


class Updater:
	def __init__(self):
		self._current = addonHandler.getCodeAddon().manifest["version"]
		self._statePath = os.path.join(NVDAState.WritePaths.configDir, "screenExplorer.json")
		self._busy = False
		self._closed = False
		menu = gui.mainFrame.sysTrayIcon.toolsMenu
		self._item = menu.Append(wx.ID_ANY, _("{name}: check for updates...").format(name=TITLE))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, lambda event: self.check(manual=True), self._item)
		core.callLater(FIRST_CHECK_DELAY, self._automaticCheck)

	def close(self):
		self._closed = True
		try:
			gui.mainFrame.sysTrayIcon.toolsMenu.Remove(self._item)
		except Exception:
			log.debugWarning("ScreenExplorer: update menu item already removed", exc_info=True)

	# --- Mémoire : date de la dernière vérification et version refusée ---

	def _load(self):
		try:
			with open(self._statePath, encoding="utf-8") as f:
				state = json.load(f)
			return state if isinstance(state, dict) else {}
		except (OSError, ValueError):
			return {}

	def _save(self, **changes):
		if not NVDAState.shouldWriteToDisk():
			return
		state = {**self._load(), **changes}  # à lire avant que l'ouverture ne vide le fichier
		try:
			with open(self._statePath, "w", encoding="utf-8") as f:
				json.dump(state, f)
		except OSError:
			log.debugWarning("ScreenExplorer: update state not saved", exc_info=True)

	# --- Vérification ---

	def _automaticCheck(self):
		if self._closed:
			return
		last = self._load().get("lastCheck", 0)
		# Au plus une fois par jour, y compris si l'horloge a reculé.
		if not isinstance(last, (int, float)) or not 0 <= time.time() - last < DAY:
			self.check(manual=False)
		core.callLater(DAY * 1000, self._automaticCheck)

	def check(self, manual):
		self._run(lambda: findUpdate(json.loads(_read(API_URL, MAX_SIZE)), self._current), self._checked, manual)

	def _run(self, work, done, manual):
		"""Exécute work hors du fil principal de NVDA, puis done(résultat, erreur, manual) dedans."""
		if self._busy:
			return
		self._busy = True

		def target():
			result = error = None
			try:
				result = work()
			except Exception as e:
				error = e
				log.debugWarning("ScreenExplorer: update failed", exc_info=True)
			wx.CallAfter(finish, result, error)

		def finish(result, error):
			self._busy = False
			if not self._closed:
				done(result, error, manual)

		threading.Thread(target=target, name="screenExplorer-update", daemon=True).start()

	def _checked(self, update, error, manual):
		if error:
			if manual:
				self._say(_("Checking for updates failed. Check your Internet connection."), wx.ICON_ERROR)
			return
		self._save(lastCheck=time.time())
		if not update:
			if manual:
				self._say(_("You already have the latest version ({version}).").format(version=self._current), wx.ICON_INFORMATION)
			return
		if not manual and self._load().get("declined") == update["version"]:
			return
		answer = gui.messageBox(
			_("Version {new} is available. You have version {current}.\nDo you want to download and install it?").format(
				new=update["version"], current=self._current
			),
			TITLE,
			wx.YES_NO | wx.ICON_QUESTION,
		)
		if answer == wx.YES:
			self._run(lambda: download(update), self._downloaded, True)
		else:
			# On ne reproposera cette version que si l'utilisateur le demande.
			self._save(declined=update["version"])

	def _downloaded(self, path, error, manual):
		if error:
			self._say(_("Downloading the update failed. Nothing was installed."), wx.ICON_ERROR)
			return
		try:
			# NVDA prend le relais : confirmation, installation et redémarrage.
			os.startfile(path)
		except OSError:
			log.debugWarning("ScreenExplorer: could not open the update", exc_info=True)
			self._say(
				_(
					"NVDA could not open the update. Install it from the Add-on Store, using the button to install from an external source. The file is here:\n{path}"
				).format(path=path),
				wx.ICON_ERROR,
			)

	@staticmethod
	def _say(message, icon):
		gui.messageBox(message, TITLE, wx.OK | icon)
