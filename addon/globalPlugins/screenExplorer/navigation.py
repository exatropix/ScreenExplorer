# Copyright (C) 2026 Exatropic
# This file is covered by the GNU General Public License, version 2.
# See the file COPYING.txt for more details.

# Explorateur d'écran aux flèches : logique spatiale.
# Ce fichier ne dépend pas de NVDA, afin de pouvoir être testé seul.

import re
import unicodedata

LEFT, RIGHT, UP, DOWN = "left", "right", "up", "down"


class Element:
	"""Un élément visible à l'écran. rect = (gauche, haut, droite, bas)."""

	__slots__ = ("rect", "obj", "text", "clickable", "interactive", "fromOcr", "window", "role", "path")

	def __init__(self, rect, text="", obj=None, clickable=False, interactive=False, fromOcr=False, window=None, role=None, path=None):
		self.rect = rect
		self.text = text
		self.obj = obj
		self.clickable = clickable
		self.interactive = interactive
		self.fromOcr = fromOcr
		self.role = role
		self.path = path  # position dans l'arbre des objets, ou None (texte reconnu)
		self.window = window  # fenêtre principale qui contient l'élément

	@property
	def center(self):
		left, top, right, bottom = self.rect
		return (left + right) // 2, (top + bottom) // 2

	def __repr__(self):
		return f"Element({self.rect}, {self.text!r})"


def _overlap(a0, a1, b0, b1):
	"""Vrai si deux intervalles se recouvrent d'au moins 30 % du plus petit."""
	return min(a1, b1) - max(a0, b0) > 0.3 * min(a1 - a0, b1 - b0)


def _distance(value, low, high):
	return max(low - value, 0, value - high)


def plainText(text):
	"""Texte en minuscules et sans accents, pour les recherches."""
	decomposed = unicodedata.normalize("NFD", (text or "").casefold())
	return "".join(c for c in decomposed if not unicodedata.combining(c))


def normalize(text):
	return re.sub(r"\W+", "", text or "").casefold()


def clip(rect, bounds):
	"""Partie visible de rect dans bounds, ou None s'il n'en reste rien d'utile."""
	left, top = max(rect[0], bounds[0]), max(rect[1], bounds[1])
	right, bottom = min(rect[2], bounds[2]), min(rect[3], bounds[3])
	if right - left < 3 or bottom - top < 3:
		return None
	return left, top, right, bottom


def contains(outer, inner):
	x, y = (inner[0] + inner[2]) // 2, (inner[1] + inner[3]) // 2
	return outer[0] <= x < outer[2] and outer[1] <= y < outer[3]


def _byRows(elements):
	"""Trie de haut en bas puis de gauche à droite, ligne par ligne."""
	result, row, limit = [], [], None
	for element in sorted(elements, key=lambda e: (e.center[1], e.rect[0])):
		if row and element.center[1] > limit:
			result.extend(sorted(row, key=lambda e: e.rect[0]))
			row = []
		if not row:
			top, bottom = element.rect[1], element.rect[3]
			limit = element.center[1] + min((bottom - top) // 2, 15)
		row.append(element)
	result.extend(sorted(row, key=lambda e: e.rect[0]))
	return result


def orderByZones(elements):
	"""Ordre de lecture qui ne mélange pas les zones de la fenêtre.

	Trier tout l'écran ligne par ligne alternerait entre une barre latérale et le texte voisin.
	On garde donc ensemble ce que l'application regroupe, et on trie les groupes selon leur position.
	"""
	placed = [e for e in elements if e.path]
	loose = [e for e in elements if not e.path]
	if len(loose) >= len(placed):
		return _byRows(elements)  # surtout du texte reconnu : seule la position est connue
	paths = {id(e): e.path for e in placed}
	for i, element in enumerate(loose):
		x, y = element.center
		near = min(placed, key=lambda e: _distance(x, e.rect[0], e.rect[2]) + _distance(y, e.rect[1], e.rect[3]))
		paths[id(element)] = near.path[:-1] + (float("inf"), i)
	return _orderTree(elements, paths, 0)


def _orderTree(elements, paths, depth):
	while len(elements) > 1:
		own, groups = [], {}
		for element in elements:
			path = paths[id(element)]
			if len(path) <= depth:
				own.append(element)
			else:
				groups.setdefault(path[depth], []).append(element)
		depth += 1
		if own or len(groups) != 1:
			blocks = [(_union(g), g) for _, g in sorted(groups.items())]
			return own + _arrange(blocks, paths, depth)
	return elements


def _union(elements):
	lefts, tops, rights, bottoms = zip(*(e.rect for e in elements))
	return min(lefts), min(tops), max(rights), max(bottoms)


def _arrange(blocks, paths, depth):
	"""Ordonne des groupes voisins : d'abord ceux empilés, puis ceux placés côte à côte."""
	if len(blocks) <= 1:
		return _orderTree(blocks[0][1], paths, depth) if blocks else []
	for axis in (1, 0):
		parts = _cut(blocks, axis)
		if len(parts) > 1:
			return [e for part in parts for e in _arrange(part, paths, depth)]
	if all(len(group) == 1 for _, group in blocks):
		return _byRows([group[0] for _, group in blocks])
	# Groupes qui se chevauchent : l'ordre donné par l'application est le plus sûr.
	return [e for _, group in blocks for e in _orderTree(group, paths, depth)]


def _cut(blocks, axis):
	"""Sépare les groupes là où une bande vide traverse tout l'espace, le long de axis."""
	parts, end = [], None
	for block in sorted(blocks, key=lambda b: b[0][axis]):
		low, high = block[0][axis], block[0][axis + 2]
		if end is None or low >= end - 3:
			parts.append([])
			end = high
		parts[-1].append(block)
		end = max(end, high)
	if len(parts) > 1:
		# Retour à l'ordre de l'application à l'intérieur de chaque partie.
		rank = {id(b): i for i, b in enumerate(blocks)}
		for part in parts:
			part.sort(key=lambda b: rank[id(b)])
	return parts


class ScreenMap:
	"""Les éléments d'une fenêtre et les déplacements possibles entre eux."""

	def __init__(self, elements):
		self.elements = orderByZones(elements)
		self._bands = self._makeBands()

	def __len__(self):
		return len(self.elements)

	def _makeBands(self):
		"""Numérote les bandes horizontales de l'écran que rien ne relie entre elles.

		Une bande entière ne doit jamais être sautée par un déplacement vertical :
		c'est ce qui évite de rater un élément isolé dans un coin.
		"""
		bands = [0] * len(self.elements)
		band, bottom = -1, None
		for i in sorted(range(len(self.elements)), key=lambda i: self.elements[i].rect[1]):
			_, top, _, low = self.elements[i].rect
			# 2 pixels de tolérance pour les lignes qui se touchent.
			if bottom is None or top >= bottom - 2:
				band += 1
				bottom = low
			bands[i] = band
			bottom = max(bottom, low)
		return bands

	def move(self, index, direction, anchor=None):
		"""Indice de l'élément voisin dans cette direction, ou None au bord.

		anchor est la coordonnée à conserver : y pour gauche/droite, x pour haut/bas.
		"""
		current = self.elements[index]
		vertical = direction in (UP, DOWN)
		sign = 1 if direction in (RIGHT, DOWN) else -1
		main = 1 if vertical else 0  # axe du déplacement
		cross = 1 - main
		if anchor is None:
			anchor = current.center[cross]
		position = (current.center[main], index)
		ahead = [
			i
			for i, e in enumerate(self.elements)
			if i != index and ((e.center[main], i) > position) == (sign > 0)
		]

		def cost(i):
			e = self.elements[i]
			if sign > 0:
				gap = e.rect[main] - current.rect[main + 2]
			else:
				gap = current.rect[main] - e.rect[main + 2]
			aside = _distance(anchor, e.rect[cross], e.rect[cross + 2])
			return max(gap, 0) + 2 * aside, abs(e.center[main] - position[0])

		aligned = [
			i
			for i in ahead
			if _overlap(
				current.rect[cross],
				current.rect[cross + 2],
				self.elements[i].rect[cross],
				self.elements[i].rect[cross + 2],
			)
		]
		if not vertical:
			return min(aligned, key=cost, default=None)
		band = self._bands[index]
		sameBand = [i for i in aligned if self._bands[i] == band]
		if sameBand:
			return min(sameBand, key=cost)
		nextBand = [i for i in range(len(self.elements)) if self._bands[i] == band + sign]
		return min(nextBand, key=cost, default=None)

	def findInitial(self, index, letter, backwards=False):
		"""Élément suivant (ou précédent) dont le nom commence par letter, en bouclant ; None si aucun."""
		count = len(self.elements)
		step = -1 if backwards else 1
		for distance in range(1, count + 1):
			i = (index + step * distance) % count
			# Les signes placés devant le nom, comme « ou •, ne comptent pas.
			if re.sub(r"^\W+", "", plainText(self.elements[i].text)).startswith(letter):
				return i
		return None

	def nearest(self, rect, text=""):
		"""Retrouve un élément après une nouvelle analyse."""
		if not self.elements:
			return None
		x, y = (rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2

		def cost(i):
			e = self.elements[i]
			same = 0 if text and e.text == text else 150
			return same + abs(e.center[0] - x) + abs(e.center[1] - y)

		return min(range(len(self.elements)), key=cost)


def removeRedundant(elements):
	"""Retire les textes et images qui ne font que répéter le contrôle qui les contient."""
	controls = [e for e in elements if e.interactive and e.text]
	result, seen, texts = [], set(), {}
	for element in elements:
		key = (element.rect, normalize(element.text), element.interactive)
		if key in seen:
			continue
		seen.add(key)
		if not element.interactive:
			text = normalize(element.text)
			if any(contains(c.rect, element.rect) and text in normalize(c.text) for c in controls):
				continue
			# Le même texte est parfois fourni deux fois au même endroit.
			if text and any(contains(rect, element.rect) for rect in texts.get(text, ())):
				continue
			texts.setdefault(text, []).append(element.rect)
		result.append(element)
	return result


def splitOcrLine(words):
	"""Découpe une ligne reconnue en groupes de mots séparés par de grands espaces.

	words : liste de (rect, texte). Sans cela, « Fichier   Édition   Aide » ne ferait qu'un élément.
	"""
	groups = []
	for rect, text in sorted(words, key=lambda w: w[0][0]):
		if groups:
			last = groups[-1]
			height = max(rect[3] - rect[1], last[0][3] - last[0][1])
			if rect[0] - last[0][2] <= height:
				old = last[0]
				last[0] = (
					min(old[0], rect[0]),
					min(old[1], rect[1]),
					max(old[2], rect[2]),
					max(old[3], rect[3]),
				)
				last[1] += " " + text
				continue
		groups.append([rect, text])
	return [(rect, text) for rect, text in groups]


def mergeOcr(elements, found):
	"""Ajoute les textes reconnus ; ceux posés sur un contrôle sans nom lui servent d'étiquette."""
	elements = list(elements)
	added = []
	for rect, text in found:
		plain = normalize(text)
		if not plain:
			continue
		around = [e for e in elements if contains(e.rect, rect)]
		if any(plain in normalize(e.text) for e in around):
			continue
		unnamed = [e for e in around if not e.text]
		if unnamed:
			target = min(unnamed, key=lambda e: (e.rect[2] - e.rect[0]) * (e.rect[3] - e.rect[1]))
			# Un grand cadre sans nom n'est pas un bouton : son contenu reste séparé.
			if target.rect[3] - target.rect[1] <= 4 * (rect[3] - rect[1]):
				target.text = text
				continue
		added.append(Element(rect, text, clickable=True, fromOcr=True))
	return elements + added
