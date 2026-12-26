#!/usr/bin/env python3
"""AGS CUT: ganti nama, ikon, dan atur subtitle otomatis. Dijalankan saat build (--apply)."""
import re
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src/crates"
NAME = "AGS CUT"
APPLY = "--apply" in sys.argv
WORD = re.compile(r"(?<![\w.\-\\])Concat(?![\w\-\\])")
STRING = re.compile(r'"(?:[^"\\]|\\.)*"', re.S)
files = {}


def get(path):
    path = ROOT / path
    if path not in files:
        files[path] = path.read_text(encoding="utf-8")
    return path


def sub(path, old, new, count=1):
    p = get(path)
    if old not in files[p]:
        sys.exit(f"GAGAL: teks tidak ditemukan di {path}: {old[:60]!r}")
    files[p] = files[p].replace(old, new, count)


def strings_only(text):
    # baris komentar dilewati agar tanda kutip di komentar tidak mengacaukan
    out, block = [], []

    def flush():
        out.append(STRING.sub(lambda m: m[0] if "://" in m[0] else WORD.sub(NAME, m[0]), "".join(block)))
        block.clear()

    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("//"):
            flush()
            out.append(line)
        else:
            block.append(line)
    flush()
    return "".join(out)


# 1) Nama yang tampil di layar
for crate in ("concat", "concat-android"):
    for p in (SRC / crate).rglob("*"):
        if p.suffix in (".rs", ".slint", ".java"):
            get(p)
            files[p] = strings_only(files[p])
for p in (SRC / "concat/locales").glob("*.json"):
    get(p)
    files[p] = WORD.sub(NAME, files[p])


# 2) Nama APK dan ID aplikasi
toml = "src/crates/concat-android/Cargo.toml"
sub(toml, 'package = "app.concat.editor"', 'package = "app.ags.cut"')
sub(toml, 'apk_name = "Concat"', 'apk_name = "AGS-CUT"')
sub(toml, 'label = "Concat"', f'label = "{NAME}"')
sub("src/crates/concat-android/java/ConcatFiles.java", "package app.concat.editor;", "package app.ags.cut;")
sub("src/crates/concat-android/src/lib.rs", '"app.concat.editor.ConcatFiles"', '"app.ags.cut.ConcatFiles"')
sub("src/crates/concat-host/src/dirs.rs", 'IDENTIFIER: &str = "app.concat.editor"', 'IDENTIFIER: &str = "app.ags.cut"')

# 3) Hapus kartu GitHub / Discord / lapor / panduan di layar awal
start = "src/crates/concat/ui/start.slint"
sub(start, "[docs, keys, code, chat, report]", "[keys]")
sub(start, "[docs, code, chat, report]", "[]")

# 4) Subtitle otomatis: tombol pindah ke depan (di samping Media)
editor = get("src/crates/concat/ui/phone/editor.slint")
button = re.compile(
    r' {12}ToolItem \{\n {16}glyph: Glyph\.waveform;\n {16}label: I18n\.t\("phone\.captions"\);\n'
    r' {16}clicked => \{ Editor\.captions\(\); \}\n {12}\}\n')
found = button.search(files[editor])
if not found:
    sys.exit("GAGAL: tombol subtitle tidak ditemukan")
files[editor] = files[editor][:found.start()] + files[editor][found.end():]
marker = "            // Beside Media: the user's own sounds.\n"
sub(editor, marker, found[0] + marker)
for lang, label in (("id", "Subtitle Otomatis"), ("en", "Auto Captions")):
    p = get(f"src/crates/concat/locales/{lang}.json")
    files[p] = re.sub(r'("phone\.captions": )"[^"]*"', rf'\1"{label}"', files[p])

# 5) Model ucapan yang lebih akurat
sub("src/crates/concat-speech/src/transcribe.rs", "];\n\nfn known(id: &str)", '''    KnownModel {
        id: "large-v3-turbo-q5_0",
        label: "Large v3 Turbo (Paling akurat)",
        blurb: "Paling akurat untuk Bahasa Indonesia; paling lambat.",
        approx_bytes: 574_041_195,
        sha256: "394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2",
        english_only: false,
    },
];

fn known(id: &str)''')

# 6) Ikon dari ags-logo.png
# pakai logo kotak; nama boleh "ags-logo.png" atau "ags-logo (1).png"
found_logos = [p for p in sorted(ROOT.glob("ags-logo*.png")) if len(set(Image.open(p).size)) == 1]
if not found_logos:
    sys.exit("GAGAL: logo kotak ags-logo*.png tidak ada di halaman utama repo")
logo = Image.open(found_logos[-1]).convert("RGBA")
icons = list((SRC / "concat-android/res").rglob("ic_launcher.png"))
icons.append(ROOT / "assets/icons/concat_logo_256.png")

if APPLY:
    for p, text in files.items():
        if p.read_text(encoding="utf-8") != text:
            p.write_text(text, encoding="utf-8")
    for p in icons:
        with Image.open(p) as old:
            size = old.size
        logo.resize(size, Image.LANCZOS).save(p)
print(f"{'DITERAPKAN' if APPLY else 'CEK SAJA'}: {len(files)} file teks, {len(icons)} ikon")
