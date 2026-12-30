# Copyright (C) 2026 Exatropic
# This file is covered by the GNU General Public License, version 2.
# See the file COPYING.txt for more details.

# Explorateur d'écran : résultat de l'analyse sous forme de liste.

import addonHandler
import wx

from .navigation import plainText

addonHandler.initTranslation()

GO, LEFT_CLICK, RIGHT_CLICK = "go", "leftClick", "rightClick"


class ElementsDialog(wx.Dialog):
	"""Liste filtrable. Après ShowModal, action et choice indiquent la demande de l'utilisateur."""

	def __init__(self, parent, title, labels, selected):
		super().__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.action = None
		self.choice = None  # indice dans labels
		self._labels = labels
		self._shown = []

		sizer = wx.BoxSizer(wx.VERTICAL)
		# L'étiquette doit être créée juste avant son contrôle pour que NVDA l'annonce.
		sizer.Add(wx.StaticText(self, label=_("&Elements:")), flag=wx.ALL, border=8)
		self.list = wx.ListBox(self, style=wx.LB_SINGLE, size=(500, 350))
		sizer.Add(self.list, proportion=1, flag=wx.EXPAND | wx.LEFT | wx.RIGHT, border=8)
		sizer.Add(wx.StaticText(self, label=_("&Filter:")), flag=wx.ALL, border=8)
		self.filter = wx.TextCtrl(self)
		sizer.Add(self.filter, flag=wx.EXPAND | wx.LEFT | wx.RIGHT, border=8)

		buttons = wx.BoxSizer(wx.HORIZONTAL)
		self._actionButtons = []
		for label, action in (
			(_("&Go to element"), GO),
			(_("&Left click"), LEFT_CLICK),
			(_("&Right click"), RIGHT_CLICK),
		):
			button = wx.Button(self, label=label)
			button.Bind(wx.EVT_BUTTON, lambda event, action=action: self._finish(action))
			buttons.Add(button, flag=wx.ALL, border=8)
			self._actionButtons.append(button)
		buttons.Add(wx.Button(self, wx.ID_CANCEL, label=_("Close")), flag=wx.ALL, border=8)
		sizer.Add(buttons)
		self._actionButtons[0].SetDefault()

		self.filter.Bind(wx.EVT_TEXT, lambda event: self._fill(self._selectedIndex()))
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, lambda event: self._finish(GO))
		self._fill(selected)
		self.SetSizerAndFit(sizer)
		self.CentreOnScreen()
		self.list.SetFocus()

	def _selectedIndex(self):
		position = self.list.GetSelection()
		return None if position == wx.NOT_FOUND else self._shown[position]

	def _fill(self, selected):
		"""Affiche les éléments qui contiennent le filtre, en gardant si possible la sélection."""
		wanted = plainText(self.filter.GetValue()).strip()
		self._shown = [i for i, label in enumerate(self._labels) if wanted in plainText(label)]
		self.list.Set([self._labels[i] for i in self._shown])
		if self._shown:
			self.list.SetSelection(self._shown.index(selected) if selected in self._shown else 0)
		for button in self._actionButtons:
			button.Enable(bool(self._shown))

	def _finish(self, action):
		self.choice = self._selectedIndex()
		if self.choice is None:
			return
		self.action = action
		self.EndModal(wx.ID_OK)
