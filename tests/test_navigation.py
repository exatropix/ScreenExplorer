import importlib.util
import pathlib
import random
import unittest

path = pathlib.Path(__file__).parents[1] / "addon/globalPlugins/screenExplorer/navigation.py"
spec = importlib.util.spec_from_file_location("navigation", path)
nav = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nav)
E = nav.Element
DIRECTIONS = (nav.LEFT, nav.RIGHT, nav.UP, nav.DOWN)


def reachable(m, start=0):
	seen, todo = {start}, [start]
	while todo:
		i = todo.pop()
		for d in DIRECTIONS:
			j = m.move(i, d)
			if j is not None and j not in seen:
				seen.add(j)
				todo.append(j)
	return seen


class Navigation(unittest.TestCase):
	def go(self, m, start, *directions):
		i = next(i for i, e in enumerate(m.elements) if e.text == start)
		for d in directions:
			i = m.move(i, d)
			if i is None:
				return None
		return m.elements[i].text

	def test_grid(self):
		m = nav.ScreenMap(
			[E((c * 100, r * 50, c * 100 + 80, r * 50 + 30), f"{r}{c}") for r in range(3) for c in range(3)]
		)
		self.assertEqual(self.go(m, "11", nav.RIGHT), "12")
		self.assertEqual(self.go(m, "11", nav.LEFT), "10")
		self.assertEqual(self.go(m, "11", nav.UP), "01")
		self.assertEqual(self.go(m, "11", nav.DOWN), "21")
		self.assertIsNone(self.go(m, "12", nav.RIGHT))
		self.assertIsNone(self.go(m, "00", nav.UP))
		self.assertEqual([e.text for e in m.elements][:4], ["00", "01", "02", "10"])

	def test_sidebar_and_content(self):
		side = [E((0, 100 + 40 * i, 150, 130 + 40 * i), f"s{i}") for i in range(5)]
		m = nav.ScreenMap(side + [E((200, 100, 900, 300), "contenu"), E((0, 10, 900, 40), "titre")])
		self.assertEqual(self.go(m, "titre", nav.DOWN), "contenu")
		self.assertEqual(self.go(m, "s0", nav.DOWN), "s1")
		self.assertEqual(self.go(m, "s3", nav.RIGHT), "contenu")
		self.assertEqual(self.go(m, "s0", nav.UP), "titre")
		self.assertEqual(len(reachable(m)), 7)

	def test_isolated_element_is_not_skipped(self):
		m = nav.ScreenMap([E((0, 0, 50, 20), "a"), E((800, 50, 850, 70), "isolé"), E((0, 100, 50, 120), "b")])
		self.assertEqual(self.go(m, "a", nav.DOWN), "isolé")
		self.assertEqual(self.go(m, "b", nav.UP), "isolé")

	def test_random_forms_are_fully_reachable(self):
		rng = random.Random(1)
		missed = total = 0
		for _ in range(300):
			elements, y = [], 0
			while len(elements) < 30:
				x = rng.randrange(0, 300)
				while x < 1000 and rng.random() < 0.8:
					w, h = rng.randrange(20, 250), rng.randrange(15, 35)
					dy = rng.randrange(0, 8)
					elements.append(E((x, y + dy, x + w, y + dy + h), str(len(elements))))
					x += w + rng.randrange(5, 200)
				y += rng.randrange(45, 90)
			m = nav.ScreenMap(elements)
			total += len(m)
			missed += len(m) - len(reachable(m))
		self.assertEqual(missed, 0, f"{missed}/{total}")

	def test_moves_never_go_backwards(self):
		rng = random.Random(2)
		for _ in range(200):
			es = []
			for i in range(25):
				x, y = rng.randrange(900), rng.randrange(700)
				es.append(E((x, y, x + rng.randrange(5, 300), y + rng.randrange(5, 200)), str(i)))
			m = nav.ScreenMap(es)
			for i in range(len(m)):
				for d in DIRECTIONS:
					seen, j = set(), i
					while j is not None:
						self.assertNotIn(j, seen, "boucle")
						seen.add(j)
						j = m.move(j, d)

	def test_redundant(self):
		button = E((0, 0, 100, 30), "Enregistrer", interactive=True)
		inner = E((10, 5, 90, 25), "Enregistrer")
		icon = E((2, 5, 9, 25), "")
		other = E((200, 5, 290, 25), "Enregistrer")
		self.assertEqual(nav.removeRedundant([button, inner, icon, other]), [button, other])

	def test_ocr(self):
		words = [((0, 0, 50, 12), "Fichier"), ((120, 0, 170, 12), "Aide"), ((175, 0, 220, 12), "en ligne")]
		self.assertEqual(
			nav.splitOcrLine(words), [((0, 0, 50, 12), "Fichier"), ((120, 0, 220, 12), "Aide en ligne")]
		)
		unnamed = E((0, 0, 100, 30), "", interactive=True)
		named = E((0, 50, 100, 80), "Quitter", interactive=True)
		r = nav.mergeOcr(
			[unnamed, named],
			[((10, 5, 90, 25), "Jouer"), ((10, 55, 90, 75), "Quitter"), ((300, 0, 350, 12), "Score"), ((0, 0, 9, 9), "—")],
		)
		self.assertEqual([e.text for e in r], ["Jouer", "Quitter", "Score"])


if __name__ == "__main__":
	unittest.main()
