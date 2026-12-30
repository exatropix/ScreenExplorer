"""Compile les traductions, puis assemble l'extension à partir du dossier addon."""
import ast
import pathlib
import re
import struct
import zipfile

base = pathlib.Path(__file__).parent


def readPo(path):
	"""Lit un fichier .po simple : {msgid: msgstr}, les pluriels étant joints par \\0."""
	entries, key = {}, None
	fields = {}

	def store():
		if "msgid" in fields:
			source = "\0".join(fields[k] for k in ("msgid", "msgid_plural") if k in fields)
			entries[source] = "\0".join(v for k, v in fields.items() if k.startswith("msgstr"))
		fields.clear()

	for line in path.read_text(encoding="utf-8").splitlines():
		match = re.match(r'(msgid|msgid_plural|msgstr(?:\[\d\])?) (".*")$', line)
		if match:
			key = match[1]
			if key == "msgid":
				store()
			fields[key] = ast.literal_eval(match[2])
		elif line.startswith('"'):
			fields[key] += ast.literal_eval(line)
	store()
	return entries


def compileMo(entries):
	"""Produit un fichier .mo (format GNU gettext)."""
	items = sorted((k.encode(), v.encode()) for k, v in entries.items() if v)
	count = len(items)
	offset = 28 + 16 * count
	tables, data = [b"", b""], b""
	for column in (0, 1):
		for item in items:
			tables[column] += struct.pack("<II", len(item[column]), offset + len(data))
			data += item[column] + b"\0"
	return struct.pack("<7I", 0x950412DE, 0, count, 28, 28 + 8 * count, 0, offset) + tables[0] + tables[1] + data


def build():
	for po in (base / "addon/locale").rglob("*.po"):
		po.with_suffix(".mo").write_bytes(compileMo(readPo(po)))
	manifest = (base / "addon/manifest.ini").read_text(encoding="utf-8")
	version = re.search(r"^version = (.+)$", manifest, re.M)[1]
	target = base / f"ScreenExplorer-{version}.nvda-addon"
	with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
		for f in sorted((base / "addon").rglob("*")):
			if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".po":
				z.write(f, f.relative_to(base / "addon").as_posix())
		print(*z.namelist(), sep="\n")
	return target


if __name__ == "__main__":
	build()
