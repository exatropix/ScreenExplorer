# Copyright (C) 2026 Exatropic
# This file is covered by the GNU General Public License, version 2.
# See the file COPYING.txt for more details.

# ScreenExplorer s'appelait « ecranFleches » jusqu'à la version 1.1.0.
# NVDA y verrait deux extensions différentes : on retire l'ancienne à l'installation.

import addonHandler
from logHandler import log

OLD_NAME = "ecranFleches"


def onInstall():
	for addon in list(addonHandler.getAvailableAddons()):
		if addon.name == OLD_NAME and not addon.isPendingRemove:
			try:
				addon.requestRemove()
			except Exception:
				log.exception("ScreenExplorer: could not remove the old add-on")
