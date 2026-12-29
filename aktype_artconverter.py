"""
Aktype ArtConverter
Konversi massal SVG ke EPS dan AI ke SVG dengan mesin Inkscape (versi 1.0 ke atas).
"""
import csv
import json
import math
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import uuid
import xml.etree.ElementTree as ET
import tkinter as tk
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageDraw

import aktype_logo

try:  # drag & drop (pip install tkinterdnd2)
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_BASE = (TkinterDnD.DnDWrapper,)
except Exception:  # noqa: BLE001
    DND_BASE = ()

try:  # pembaca file .ai (pip install pypdf)
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import NameObject, RectangleObject
    HAS_PYPDF = True
except Exception:  # noqa: BLE001
    HAS_PYPDF = False

try:  # penyesuai SVG untuk MiriCanvas (pip install picosvg)
    import miricanvas
except Exception:  # noqa: BLE001
    miricanvas = None


def resource_path(name):
    """Lokasi file bawaan, baik saat dijalankan biasa maupun sebagai .exe PyInstaller."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


APP_NAME = "Aktype ArtConverter"
APP_VERSION = "2.0"
INKSCAPE_URL = "https://inkscape.org/release/"
# Pembaruan otomatis lewat GitHub Releases. Ganti USERNAME/NAMA-REPO dengan milik Anda,
# contoh: "namaanda/nama-repo". Repositori harus PUBLIK.
# Selama masih berawalan USERNAME, pengecekan pembaruan dimatikan.
GITHUB_REPO = "AlbyKania84/AktypeArtConverter"

# ======== UBAH BAGIAN INI SESUAI IDENTITAS ANDA ========
AUTHOR = "AKTYPE studio Official"
CONTACT = "doniiskha84@gmail.com"
WEBSITE = ""            # opsional, contoh: "https://situsanda.com" (kosongkan jika tidak ada)
COPYRIGHT_YEAR = 2026

# Isi URL lengkap (diawali https://) untuk yang Anda punya. Yang dikosongkan
# ("") tidak akan ditampilkan. Boleh tambah baris baru dengan format yang sama.
DONATE_LINKS = [
    ("Saweria", "https://saweria.co/Doniiskha"),      # contoh: "https://saweria.co/namaanda"
    ("Trakteer", ""),     # contoh: "https://trakteer.id/namaanda"
    ("Ko-fi", ""),        # contoh: "https://ko-fi.com/namaanda"
    ("PayPal", ""),       # contoh: "https://paypal.me/namaanda"
]
SOCIAL_LINKS = [
    ("Instagram", "https://www.instagram.com/doniiskha?evlk=MTZ1ZHY3Mm9xbTZ1OQ=="),    # contoh: "https://instagram.com/namaanda"
    ("YouTube", "https://www.youtube.com/channel/UCyGIusGTuunhb0fnEwb-H7Q"),
    ("Facebook", "https://www.facebook.com/share/1CtaFm7FfV/"),
    ("TikTok", ""),
    ("Telegram", ""),
    ("WhatsApp", "https://wa.me/6282218919857"),     # contoh: "https://wa.me/628123456789"
    ("GitHub", ""),
]
DONATE_MESSAGE = ("Aplikasi ini gratis dipakai. Jika bermanfaat dan Anda ingin mendukung "
                  "pengembangan berikutnya, Anda bisa berdonasi secara sukarela lewat "
                  "tautan di bawah. Terima kasih banyak!")
# =======================================================


def active_links(links):
    """Hanya tautan http(s) yang URL-nya sudah diisi."""
    return [(n, u.strip()) for n, u in links
            if u and u.strip().lower().startswith(("http://", "https://"))]


def open_link(url):
    if url.lower().startswith(("http://", "https://")):
        webbrowser.open(url)


ABOUT_TEXT = f"""{APP_NAME} mengubah file vektor untuk situs stok: satu folder SVG menjadi EPS, \
atau satu file Adobe Illustrator menjadi SVG per artboard. Mesin konversinya Inkscape.

Sebelumnya bernama SVG to EPS Converter By Doni.

Dibuat oleh : {AUTHOR}
Kontak : {CONTACT}""" + (f"\nSitus : {WEBSITE}" if WEBSITE else "") + f"""

© {COPYRIGHT_YEAR} {AUTHOR}. Semua hak dilindungi."""

HELP_TEXT = """SVG ke EPS

1. Tarik folder berisi SVG ke jendela aplikasi, atau klik kotak besar untuk memilihnya.
2. Atur opsi di sebelah kanan bila perlu. Untuk Shutterstock, biarkan "Ukuran Shutterstock" dan "Pangkas kanvas" menyala.
3. Klik "Konversi ke EPS". Hasil dan laporan CSV tersimpan di subfolder EPS, kecuali Anda mengubah "Simpan ke".

AI ke SVG

1. Tarik file .ai ke jendela aplikasi. Mode berpindah sendiri.
2. Biarkan "Fit to art" menyala agar ukuran SVG mengikuti gambarnya. Matikan jika ukurannya harus sama dengan artboard.
3. Klik "Pecah jadi SVG". Hasilnya nama-file-01.svg, nama-file-02.svg, sesuai urutan artboard. Artboard kosong dilewati.

File .ai harus disimpan dengan opsi "Create PDF Compatible File" (bawaan Illustrator). Pakai Inkscape 1.3 ke atas agar bentuk huruf persis dan layer tersembunyi tidak ikut. Illustrator tidak perlu terpasang.

Mode Vecteezy

Filter (blur dan bayangan) diabaikan dan setiap EPS diperiksa. File bertanda RASTER akan ditolak Vecteezy. Penyebab lain: gambar bitmap, transparansi, atau mask. Ubah di editor, lalu ekspor ulang SVG-nya.

Mode MiriCanvas

Garis dan teks menjadi bidang, clipping mask dipotong, warna mirip disatukan, warna putih murni dan #353840 diganti yang hampir sama, dan ukuran file dijaga di bawah 150 KB.
[CEK] Tampilan SVG berubah. Versi PNG yang sama dengan desain asli ada di subfolder PNG; pilih salah satu.
[PNG] Berisi bitmap, efek, atau terlalu rumit, jadi hanya disimpan sebagai PNG.
Keputusan akhir tetap pada peninjau MiriCanvas.

Pintasan

Ctrl+O memilih file atau folder. Ctrl+Enter memulai. Esc membatalkan.

Bila ada error saat konversi, turunkan "Proses paralel" ke 1. Syarat situs stok bisa berubah, jadi selalu cek halaman kontributornya."""

LICENSE_TEXT = f"""Pemberitahuan pihak ketiga

Konversi dilakukan oleh Inkscape (https://inkscape.org), perangkat lunak bebas \
berlisensi GNU GPL. Inkscape tidak dibundel dalam aplikasi ini; pengguna memasangnya sendiri.

Aplikasi ini dibangun dengan Python, Tkinter, CustomTkinter, tkinterdnd2, Pillow, pypdf, lxml, dan \
picosvg. Huruf Chakra Petch dan IBM Plex Sans berlisensi SIL Open Font License 1.1.

{APP_NAME} adalah karya independen dan tidak berafiliasi dengan, \
disponsori, atau didukung oleh Inkscape, Adobe, Shutterstock, MiriCanvas, maupun pihak lain mana pun.
Nama dan merek dagang milik pemiliknya masing-masing.

Aplikasi ini disediakan "apa adanya" tanpa jaminan apa pun. Pengguna bertanggung jawab \
memeriksa hasil konversi dan memastikan file memenuhi persyaratan platform tujuan."""
SETTINGS_FILE = os.path.join(os.path.expanduser("~"), ".aktype_artconverter.json")
OLD_SETTINGS_FILE = os.path.join(os.path.expanduser("~"), ".svg2eps_settings.json")  # sebelum v2.0
TIMEOUT_PER_FILE = 180  # detik
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


# ---------------------------------------------------------------- Inkscape
def find_inkscape(saved_path=""):
    """Cari lokasi inkscape.com / inkscape.exe."""
    candidates = []
    if saved_path:
        candidates.append(saved_path)

    for name in ("inkscape.com", "inkscape.exe", "inkscape"):
        found = shutil.which(name)
        if found:
            candidates.append(found)

    roots = [
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs"),
    ]
    for root in roots:
        for exe in ("inkscape.com", "inkscape.exe"):
            candidates.append(os.path.join(root, "Inkscape", "bin", exe))

    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return ""


def inkscape_version(path):
    try:
        out = subprocess.run(
            [path, "--version"], capture_output=True, text=True,
            timeout=60, creationflags=NO_WINDOW,
        )
        return (out.stdout or out.stderr).strip().splitlines()[0]
    except Exception:
        return ""


# Syarat Shutterstock untuk EPS: ukuran gambar (bounding box) 4 - 25 MP, file maks 100 MB.
# 1 point EPS dihitung sebagai 1 piksel.
STOCK_MIN_MP = 4.0
STOCK_MAX_MP = 25.0
STOCK_TRIGGER_MIN = 4.3   # di bawah ini diperbesar (ada margin pengaman)
STOCK_TRIGGER_MAX = 24.0  # di atas ini diperkecil
STOCK_MAX_FILE_MB = 100

_UNIT_TO_PX = {"": 1.0, "px": 1.0, "pt": 96 / 72, "pc": 16.0, "mm": 96 / 25.4,
               "cm": 96 / 2.54, "in": 96.0, "q": 96 / 101.6}
_ROOT_RE = re.compile(r"<svg\b[^>]*>", re.S | re.I)


def _attr(tag, name):
    m = re.search(r"\s" + name + r"\s*=\s*(\"([^\"]*)\"|'([^']*)')", tag)
    if not m:
        return None
    return m.group(2) if m.group(2) is not None else m.group(3)


def _length_px(text):
    """'500', '500px', '10cm' -> px. Persen / tidak valid -> None."""
    if not text:
        return None
    m = re.match(r"^\s*([+-]?[0-9]*\.?[0-9]+(?:[eE][+-]?[0-9]+)?)\s*([a-zA-Z%]*)\s*$", text)
    if not m or m.group(2) == "%":
        return None
    unit = m.group(2).lower()
    if unit not in _UNIT_TO_PX:
        return None
    return float(m.group(1)) * _UNIT_TO_PX[unit]


def scale_svg_text(text, factor):
    """Skalakan SVG dengan mengubah width/height (dalam pt) pada tag <svg>.
    viewBox dipertahankan sehingga seluruh isi ikut membesar. Return None jika gagal."""
    m = _ROOT_RE.search(text)
    if not m:
        return None
    tag = m.group(0)

    vb = None
    vb_raw = _attr(tag, "viewBox")
    if vb_raw:
        try:
            nums = [float(x) for x in re.split(r"[\s,]+", vb_raw.strip())]
            if len(nums) == 4 and nums[2] > 0 and nums[3] > 0:
                vb = nums
        except ValueError:
            vb = None

    w_px = _length_px(_attr(tag, "width"))
    h_px = _length_px(_attr(tag, "height"))
    if w_px is None and vb:
        w_px = vb[2]
    if h_px is None and vb:
        h_px = vb[3]
    if not w_px or not h_px:
        return None
    if vb is None:
        vb = [0, 0, w_px, h_px]

    new_w = w_px * 0.75 * factor  # px -> pt, lalu skala
    new_h = h_px * 0.75 * factor

    for name in ("width", "height", "viewBox"):
        tag = re.sub(r"\s" + name + r"\s*=\s*(\"[^\"]*\"|'[^']*')", "", tag)
    add = (f' width="{new_w:.4f}pt" height="{new_h:.4f}pt" '
           f'viewBox="{vb[0]:g} {vb[1]:g} {vb[2]:g} {vb[3]:g}"')
    self_closing = tag.rstrip().endswith("/>")
    tag = re.sub(r"\s*/?>$", "", tag) + add + ("/>" if self_closing else ">")
    return text[:m.start()] + tag + text[m.end():]


def read_eps_size(path):
    """Baca ukuran gambar (lebar, tinggi dalam point) dari header EPS."""
    try:
        with open(path, "rb") as f:
            head = f.read(8192).decode("latin-1", errors="replace")
    except OSError:
        return None
    for key in ("HiResBoundingBox", "BoundingBox"):
        m = re.search(r"%%" + key + r":\s*([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", head)
        if m:
            x1, y1, x2, y2 = (float(v) for v in m.groups())
            if x2 > x1 and y2 > y1:
                return x2 - x1, y2 - y1
    return None


# Penanda objek bitmap pada keluaran PostScript Cairo/Inkscape (gambar = "<< /ImageType 1 ... >> image").
RASTER_MARKERS = (b"/ImageType",)


def eps_has_raster(path):
    """True bila EPS memuat objek bitmap. Penyebab umum: filter (blur/bayangan),
    transparansi, mask, atau gambar <image> tersemat di SVG."""
    keep = max(len(m) for m in RASTER_MARKERS)
    try:
        with open(path, "rb") as f:
            tail = b""
            while True:
                chunk = f.read(4 * 1024 * 1024)
                if not chunk:
                    return False
                data = tail + chunk
                if any(m in data for m in RASTER_MARKERS):
                    return True
                tail = data[-keep:]
    except OSError:
        return False


def raster_hints(src):
    """Tebakan penyebab raster dari isi SVG (hanya petunjuk untuk pengguna)."""
    try:
        with open(src, "rb") as f:
            text = f.read().decode("utf-8", errors="ignore")
    except OSError:
        return ""
    hints = []
    if re.search(r"<image\b", text, re.I):
        hints.append("gambar bitmap tersemat")
    if re.search(r"<filter\b|filter\s*[:=]", text, re.I):
        hints.append("efek filter")
    if re.search(r"<mask\b|\bmask\s*[:=]", text, re.I):
        hints.append("mask")
    vals = re.findall(r"opacity\s*[:=]\s*[\"']?([0-9]*\.?[0-9]+)", text, re.I)
    if any(float(v) < 1 for v in vals):
        hints.append("transparansi (opacity)")
    return ", ".join(hints)


def inkscape_supports(inkscape, flag):
    """True bila Inkscape mengenal opsi tsb; True juga bila tidak bisa dipastikan."""
    got_output = False
    for arg in ("--help-all", "--help"):
        try:
            res = subprocess.run([inkscape, arg], capture_output=True, text=True,
                                 timeout=30, creationflags=NO_WINDOW)
        except Exception:  # noqa: BLE001
            return True
        out = (res.stdout or "") + (res.stderr or "")
        if flag in out:
            return True
        got_output = got_output or bool(out.strip())
    return not got_output


def _run_inkscape(inkscape, src, dst, opts):
    """Jalankan Inkscape sekali. Return (ok, pesan_error)."""
    cmd = [inkscape, src, "--export-type=eps", f"--export-filename={dst}",
           f"--export-ps-level={opts['ps_level']}"]
    if opts.get("text_to_path"):
        cmd.append("--export-text-to-path")
    if opts.get("area_drawing"):
        cmd.append("--export-area-drawing")  # ukuran EPS = ukuran gambar
    if opts.get("ignore_filters"):
        cmd.append("--export-ignore-filters")  # filter tidak dirasterisasi ke dalam EPS
    try:
        res = subprocess.run(cmd, capture_output=True, text=True,
                             timeout=TIMEOUT_PER_FILE, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        return False, f"Timeout > {TIMEOUT_PER_FILE} detik"
    except Exception as e:  # noqa: BLE001
        return False, str(e)
    if res.returncode == 0 and os.path.isfile(dst) and os.path.getsize(dst) > 0:
        return True, ""
    err = (res.stderr or res.stdout or "Output kosong").strip().splitlines()
    return False, (err[-1] if err else "Gagal")


def _make_scaled_copy(src, factor):
    """Buat salinan SVG yang diskalakan; return path sementara atau None."""
    try:
        with open(src, "rb") as f:
            text = f.read().decode("utf-8", errors="surrogateescape")
        new_text = scale_svg_text(text, factor)
        if new_text is None:
            return None
        data = new_text.encode("utf-8", errors="surrogateescape")
    except OSError:
        return None
    name = f".__s2e_{uuid.uuid4().hex[:8]}.svg"
    # utamakan folder yang sama (agar gambar tertaut tetap ketemu), cadangan: folder temp
    for folder in (os.path.dirname(src), os.environ.get("TEMP", "") or "/tmp"):
        try:
            tmp = os.path.join(folder, name)
            with open(tmp, "wb") as f:
                f.write(data)
            return tmp
        except OSError:
            continue
    return None


def _convert_core(inkscape, src, dst, opts, stop_event):
    """Konversi satu file. Return (status, pesan, durasi)."""
    t0 = time.time()
    if stop_event.is_set():
        return "BATAL", "Dibatalkan pengguna", 0.0
    if os.path.exists(dst) and not opts["overwrite"]:
        return "DILEWATI", "File EPS sudah ada", 0.0

    os.makedirs(os.path.dirname(dst), exist_ok=True)
    ok, err = _run_inkscape(inkscape, src, dst, opts)
    if not ok:
        return "GAGAL", err, time.time() - t0
    if not opts.get("stock"):
        return "BERHASIL", "OK", time.time() - t0

    # ---- mode Syarat Stock: pastikan 4 - 25 MP
    size = read_eps_size(dst)
    if size is None:
        return "BERHASIL", "OK (ukuran EPS tidak terbaca, cek manual)", time.time() - t0
    mp = size[0] * size[1] / 1e6
    note = ""
    if mp < STOCK_TRIGGER_MIN or mp > STOCK_TRIGGER_MAX:
        target = max(STOCK_MIN_MP + 0.5, min(STOCK_MAX_MP - 1.0, float(opts["target_mp"])))
        factor = math.sqrt(target / mp)
        tmp = _make_scaled_copy(src, factor)
        if tmp is None:
            return ("GAGAL", f"Ukuran {mp:.2f} MP (di luar 4-25 MP) dan SVG tidak punya "
                    "ukuran/viewBox sehingga tidak bisa diskalakan otomatis",
                    time.time() - t0)
        try:
            ok, err = _run_inkscape(inkscape, tmp, dst, opts)
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
        if not ok:
            return "GAGAL", err, time.time() - t0
        size = read_eps_size(dst) or size
        new_mp = size[0] * size[1] / 1e6
        note = f" (diskalakan {factor:.2f}x dari {mp:.2f} MP)"
        mp = new_mp

    file_mb = os.path.getsize(dst) / 1048576
    if mp < STOCK_MIN_MP or mp > STOCK_MAX_MP:
        return "GAGAL", f"Ukuran {mp:.2f} MP masih di luar 4-25 MP", time.time() - t0
    if file_mb > STOCK_MAX_FILE_MB:
        return "GAGAL", f"File {file_mb:.0f} MB melebihi batas {STOCK_MAX_FILE_MB} MB", time.time() - t0
    return "BERHASIL", f"OK - {mp:.2f} MP{note}", time.time() - t0


def convert_one(inkscape, src, dst, opts, stop_event):
    """Konversi satu file + (mode Vecteezy) periksa bahwa EPS tidak berisi raster."""
    status, msg, dt = _convert_core(inkscape, src, dst, opts, stop_event)
    if status == "BERHASIL" and opts.get("check_raster") and eps_has_raster(dst):
        hints = raster_hints(src)
        cause = f" Kemungkinan penyebab: {hints}." if hints else ""
        return ("RASTER", "EPS berisi objek raster, akan ditolak Vecteezy." + cause +
                " Ubah bagian itu di editor lalu ekspor ulang SVG.", dt)
    return status, msg, dt


# ------------------------------------------------------------ AI -> SVG (banyak artboard)
AI_FONT_FLAG = "--pdf-font-strategy"  # ada sejak Inkscape 1.3
_SVG_SHAPES = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon",
               "text", "image", "use"}
_SVG_NOT_DRAWN = {"defs", "clipPath", "mask", "symbol", "pattern", "marker", "metadata"}


class AiError(Exception):
    """File .ai tidak bisa dibaca; pesannya ditampilkan ke pengguna."""


def split_ai(src, out_dir):
    """Pecah .ai menjadi satu PDF per artboard di out_dir. Return daftar path sesuai urutan.

    File .ai yang "PDF compatible" adalah PDF dengan satu halaman per artboard. Dipecah lebih
    dulu karena opsi pilih halaman di Inkscape berbeda antara versi 1.0-1.2 dan 1.3+."""
    if not HAS_PYPDF:
        raise AiError("Modul pypdf belum terpasang (pip install pypdf).")
    not_pdf = AiError('File .ai ini tidak menyimpan data PDF. Buka di Illustrator, pilih Save As, '
                      'lalu centang "Create PDF Compatible File".')
    try:
        with open(src, "rb") as f:
            if b"%PDF-" not in f.read(1024):
                raise not_pdf
        reader = PdfReader(src)
        if reader.is_encrypted and not reader.decrypt(""):
            raise AiError("File .ai ini dikunci kata sandi.")
        if not len(reader.pages):
            raise AiError("File .ai ini tidak berisi artboard.")
        # tanpa data PDF, Illustrator menulis satu halaman berisi teks pemberitahuan ini
        if len(reader.pages) == 1:
            try:
                text = " ".join((reader.pages[0].extract_text() or "").split()).lower()
            except Exception:  # noqa: BLE001 - teks tidak terbaca bukan masalah
                text = ""
            if "saved without pdf content" in text:
                raise not_pdf

        layers = reader.trailer["/Root"].get("/OCProperties")
        paths = []
        for i, page in enumerate(reader.pages, 1):
            for key in ("/PieceInfo", "/Thumb", "/Metadata"):  # data internal, sangat besar
                if key in page:
                    del page[key]
            artboard = RectangleObject([float(v) for v in page.trimbox])
            writer = PdfWriter()
            new = writer.add_page(page)
            new.mediabox = new.cropbox = new.bleedbox = new.trimbox = new.artbox = artboard
            if layers is not None:  # status layer tersembunyi
                writer._root_object[NameObject("/OCProperties")] = layers.clone(writer)
            path = os.path.join(out_dir, f"{i}.pdf")
            writer.write(path)
            paths.append(path)
        return paths
    except AiError:
        raise
    except Exception as e:  # noqa: BLE001
        raise AiError(f"File .ai tidak bisa dibaca: {e}") from e


def ai_output_paths(src, out_dir, count):
    """nama-01.svg, nama-02.svg, ... (seperti Illustrator)."""
    stem = os.path.splitext(os.path.basename(src))[0]
    width = max(2, len(str(count)))
    return [os.path.join(out_dir, f"{stem}-{i:0{width}d}.svg") for i in range(1, count + 1)]


def svg_is_empty(path):
    """True bila SVG tidak menggambar apa pun (artboard kosong)."""
    def drawn(node):
        for child in node:
            name = str(child.tag).rsplit("}", 1)[-1]
            hidden = re.search(r"display\s*:\s*none", child.get("style", ""))
            if name in _SVG_NOT_DRAWN or hidden or child.get("display") == "none":
                continue
            if name in _SVG_SHAPES or drawn(child):
                return True
        return False
    try:
        return not drawn(ET.parse(path).getroot())
    except (OSError, ET.ParseError):
        return False


def svg_to_illustrator_units(path):
    """Inkscape menulis 1 pt = 1,333 px, Illustrator 1 pt = 1 px. Samakan dengan Illustrator:
    artboard 500 px menjadi SVG 500 px. Return (lebar, tinggi) atau None."""
    with open(path, "rb") as f:
        text = f.read().decode("utf-8", errors="surrogateescape")
    m = _ROOT_RE.search(text)
    if not m:
        return None
    tag = m.group(0)
    w, h = _length_px(_attr(tag, "width")), _length_px(_attr(tag, "height"))
    if not w or not h or not _attr(tag, "viewBox"):
        return None
    w, h = w * 0.75, h * 0.75
    for name, val in (("width", w), ("height", h)):
        num = f"{val:.3f}".rstrip("0").rstrip(".")
        tag = re.sub(r"(\s)" + name + r"\s*=\s*(\"[^\"]*\"|'[^']*')",
                     rf'\g<1>{name}="{num}"', tag, count=1)
    with open(path, "wb") as f:
        f.write((text[:m.start()] + tag + text[m.end():]).encode(
            "utf-8", errors="surrogateescape"))
    return w, h


def convert_artboard(inkscape, pdf, dst, opts, stop_event):
    """Satu artboard (PDF satu halaman) -> SVG. Return (status, pesan, durasi)."""
    t0 = time.time()
    if stop_event.is_set():
        return "BATAL", "Dibatalkan pengguna", 0.0
    if os.path.exists(dst) and not opts["overwrite"]:
        return "DILEWATI", "File SVG sudah ada", 0.0
    tmp = os.path.splitext(pdf)[0] + ".svg"
    cmd = [inkscape, pdf, "--export-type=svg", "--export-plain-svg",
           "--export-area-drawing" if opts["fit"] else "--export-area-page",
           f"--export-filename={tmp}"]
    if opts["text_to_path"]:
        cmd.append("--export-text-to-path")
        if opts.get("font_strategy"):
            cmd.append(AI_FONT_FLAG + "=draw-all")  # bentuk huruf dari font di dalam .ai
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                             timeout=TIMEOUT_PER_FILE, creationflags=NO_WINDOW)
        if res.returncode != 0 or not os.path.isfile(tmp) or not os.path.getsize(tmp):
            err = (res.stderr or res.stdout or "").strip().splitlines()
            return "GAGAL", (err[-1] if err else "Output kosong"), time.time() - t0
        if svg_is_empty(tmp):
            return "DILEWATI", "Artboard kosong", time.time() - t0
        size = svg_to_illustrator_units(tmp)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(tmp, dst)
    except subprocess.TimeoutExpired:
        return "GAGAL", f"Timeout > {TIMEOUT_PER_FILE} detik", time.time() - t0
    except Exception as e:  # noqa: BLE001
        return "GAGAL", str(e), time.time() - t0
    return ("BERHASIL", f"OK - {size[0]:.0f} x {size[1]:.0f} px" if size else "OK",
            time.time() - t0)


def ai_png_path(dst):
    """hasil/nama-01.svg -> hasil/PNG/nama-01.png"""
    folder, name = os.path.split(dst)
    return os.path.join(folder, "PNG", os.path.splitext(name)[0] + ".png")


def export_miri_png(inkscape, svg, dst, size):
    """PNG transparan sesuai batas ukuran MiriCanvas. Return catatan (kosong bila sesuai)."""
    scale, fits = miricanvas.png_scale(*size)
    side = ("--export-width", size[0]) if size[0] >= size[1] else ("--export-height", size[1])
    src = os.path.splitext(svg)[0] + "_png.svg"
    tmp = os.path.splitext(svg)[0] + ".png"
    with open(svg, encoding="utf-8", errors="surrogateescape") as f:
        text = miricanvas.replace_forbidden_colors(f.read())
    with open(src, "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write(text)
    res = subprocess.run(
        [inkscape, src, "--export-type=png", "--export-area-page",
         "--export-background-opacity=0", f"{side[0]}={round(side[1] * scale)}",
         f"--export-filename={tmp}"],
        capture_output=True, text=True, errors="replace",
        timeout=TIMEOUT_PER_FILE, creationflags=NO_WINDOW)
    if res.returncode != 0 or not os.path.isfile(tmp):
        raise RuntimeError("PNG gagal dibuat: " + (res.stderr or "").strip()[-200:])
    miricanvas.set_png_dpi(tmp)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(tmp, dst)
    return "" if fits else " (terlalu pipih: sisi pendek PNG di bawah 700 px)"


def convert_artboard_miri(inkscape, pdf, dst, opts, stop_event):
    """Seperti convert_artboard, tetapi hasilnya disesuaikan dengan syarat MiriCanvas.
    Return (status, pesan, durasi, file_hasil)."""
    t0 = time.time()
    png = ai_png_path(dst)
    if not opts["overwrite"] and (os.path.exists(dst) or os.path.exists(png)):
        return "DILEWATI", "File hasil sudah ada", 0.0, dst
    raw = os.path.splitext(pdf)[0] + "_raw.svg"
    status, msg, _ = convert_artboard(
        inkscape, pdf, raw, dict(opts, overwrite=True, fit=True, text_to_path=True), stop_event)
    if status != "BERHASIL":
        return status, msg, time.time() - t0, dst
    try:
        with open(raw, "rb") as f:
            tag = _ROOT_RE.search(f.read().decode("utf-8", errors="ignore")).group(0)
        size = _length_px(_attr(tag, "width")), _length_px(_attr(tag, "height"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            rep = miricanvas.make_svg(raw, dst, opts["max_colors"])
        except miricanvas.NotSuitable as e:
            note = export_miri_png(inkscape, raw, png, size)
            return ("PNG", f"Tidak cocok jadi SVG: {e}. Disimpan sebagai PNG{note}",
                    time.time() - t0, png)
        info = f"{rep['after']} warna, {rep['kb']:.0f} KB"
        if not rep["changed"]:
            return "BERHASIL", f"OK - {info}", time.time() - t0, dst
        why = []
        if rep["gradients"]:
            why.append("gradasi menjadi warna polos")
        if rep["before"] > rep["after"]:
            why.append(f"{rep['before']} warna menjadi {rep['after']}")
        note = export_miri_png(inkscape, raw, png, size)
        return ("CEK", f"{', '.join(why)} ({info}). Versi asli ada di folder PNG{note}",
                time.time() - t0, dst)
    except subprocess.TimeoutExpired:
        return "GAGAL", f"Timeout > {TIMEOUT_PER_FILE} detik", time.time() - t0, dst
    except Exception as e:  # noqa: BLE001
        return "GAGAL", str(e), time.time() - t0, dst


# ------------------------------------------------------------ Pembaruan (GitHub)
def update_enabled():
    return "/" in GITHUB_REPO and not GITHUB_REPO.upper().startswith("USERNAME")


def parse_version(text):
    """'v1.7' / '1.7.2' -> (1, 7, 2) agar bisa dibandingkan."""
    nums = re.findall(r"\d+", text or "")
    return tuple(int(n) for n in nums[:4]) or (0,)


def fetch_latest_release(repo, timeout=8):
    """Ambil rilis terbaru dari GitHub. Return dict, atau lempar exception bila gagal."""
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={"User-Agent": "Aktype-ArtConverter", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    tag = str(data.get("tag_name", ""))
    exes = [a for a in data.get("assets", [])
            if str(a.get("name", "")).lower().endswith(".exe")]
    link = ""
    for a in exes:  # utamakan installer (nama mengandung "setup")
        if "setup" in a["name"].lower():
            link = a.get("browser_download_url", "")
            break
    if not link and exes:
        link = exes[0].get("browser_download_url", "")
    page = data.get("html_url", "")
    return {"version": tag.lstrip("vV"), "page": page, "download": link or page,
            "notes": (data.get("body") or "").strip()}


# --------------------------------------------------------------------- GUI
# Setiap warna berupa pasangan (mode terang, mode gelap).
BG = ("#F1F0F7", "#07060E")
PANEL = ("#FFFFFF", "#100E20")
RAISED = ("#E4E2F0", "#221F40")
RAISED_HOVER = ("#D6D3E8", "#322E5C")
LINE = ("#D3D0E4", "#2A2650")
INK = ("#15122B", "#F3F1FF")
MUTED = ("#5F5A7D", "#B4B0D0")
ACCENT = ("#00798A", "#2EF2FF")
ACCENT_HOVER = ("#00626F", "#9AF9FF")
ON_ACCENT = ("#FFFFFF", "#07060E")
MARK_RED = ("#D3142A", "#FF2338")   # hanya untuk segitiga logo
MARK_IDLE = ("#C9C5DE", "#3A3568")  # badan logo sebelum terisi
OK = ("#1B7A3D", "#6BE39A")
ERR = ("#BE1226", "#FF7A88")
WARN = ("#8F5600", "#FFB52E")

FONT_HEAD = "Chakra Petch"
FONT_BODY = "IBM Plex Sans"
FONT_FILES = ("ChakraPetch-Bold.ttf", "IBMPlexSans-Regular.ttf", "IBMPlexSans-Bold.ttf")

MODES = {"svg": "SVG ke EPS", "ai": "AI ke SVG"}
START_LABEL = {"svg": "Konversi ke EPS", "ai": "Pecah jadi SVG"}


def load_fonts():
    """Pakai huruf bawaan aplikasi tanpa memasangnya ke Windows."""
    for name in FONT_FILES:
        path = resource_path(os.path.join("assets", name))
        if os.name == "nt":
            try:
                import ctypes
                ctypes.windll.gdi32.AddFontResourceExW(path, 0x10, 0)  # FR_PRIVATE
            except Exception:  # noqa: BLE001
                pass
        else:
            ctk.FontManager.load_font(path)


def windows_prefers_dark():
    """True bila Windows diatur ke mode gelap (untuk aplikasi)."""
    if os.name != "nt":
        return False
    try:
        import winreg
        key = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except Exception:  # noqa: BLE001
        return False


def mark_image(height, level=0.0, hot=False, solid=False):
    """Logo Aktype untuk antarmuka, tajam sampai skala layar 300%."""
    def one(i):
        body = INK[i] if solid else MARK_IDLE[i]
        return aktype_logo.mark(height * 3, body, ACCENT[i] if hot else MARK_RED[i],
                                fill=ACCENT[i], level=level)
    return ctk.CTkImage(one(0), one(1), size=(round(height * aktype_logo.ASPECT), height))


def theme_image():
    """Lingkaran setengah terisi: tombol ganti mode terang/gelap."""
    def one(color):
        img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((14, 14, 114, 114), outline=color, width=11)
        d.pieslice((14, 14, 114, 114), -90, 90, fill=color)
        return img.resize((64, 64), Image.LANCZOS)
    return ctk.CTkImage(one(INK[0]), one(INK[1]), size=(18, 18))


def shorten(text, limit):
    """Potong bagian tengah teks panjang supaya awal dan akhirnya tetap terbaca."""
    if len(text) <= limit:
        return text
    head = (limit - 1) // 2
    return text[:head] + "…" + text[-(limit - 1 - head):]


class Stepper(ctk.CTkFrame):
    """Angka dengan tombol kurang dan tambah; nilainya selalu di dalam batas."""

    def __init__(self, parent, app, var, low, high, step=1, suffix=""):
        super().__init__(parent, fg_color=RAISED, corner_radius=8)
        self.var, self.low, self.high, self.step, self.suffix = var, low, high, step, suffix
        opts = dict(width=24, height=22, corner_radius=6, fg_color="transparent",
                    hover_color=RAISED_HOVER, text_color=INK,
                    text_color_disabled=MUTED, font=app.font_bold)
        self.minus = ctk.CTkButton(self, text="−", command=lambda: self.move(-1), **opts)
        self.minus.pack(side="left", padx=(3, 0), pady=3)
        self.label = ctk.CTkLabel(self, width=50, height=22, text="", font=app.font_body,
                                  text_color=INK)
        self.label.pack(side="left")
        self.plus = ctk.CTkButton(self, text="+", command=lambda: self.move(1), **opts)
        self.plus.pack(side="left", padx=(0, 3), pady=3)
        self.move(0)

    def move(self, direction):
        try:
            value = float(self.var.get())
        except (ValueError, tk.TclError):
            value = self.low
        value = max(self.low, min(self.high, value + direction * self.step))
        self.var.set(int(value) if self.step == 1 else value)
        self.label.configure(text=f"{value:g}".replace(".", ",") + self.suffix)

    def enable(self, on):
        for b in (self.minus, self.plus):
            b.configure(state="normal" if on else "disabled")
        self.label.configure(text_color=INK if on else MUTED)


class App(ctk.CTk, *DND_BASE):
    def __init__(self):
        load_fonts()
        s = self.load_settings()
        theme = s.get("theme")
        if theme not in ("light", "dark"):  # belum pernah dipilih: ikuti tema Windows
            theme = "dark" if windows_prefers_dark() else "light"
        self.theme_name = theme
        ctk.set_appearance_mode(theme)
        super().__init__(fg_color=BG)
        self.has_dnd = False
        if DND_BASE:
            try:
                self.TkdndVersion = TkinterDnD._require(self)
                self.has_dnd = True
            except Exception:  # noqa: BLE001
                pass
        self.title(APP_NAME)
        self.set_icon(self)
        self.geometry("920x590")
        self.minsize(840, 560)

        self.q = queue.Queue()
        self.stop_event = threading.Event()
        self.worker = None
        self.results = []
        self.total = 0
        self.done = 0
        self.out_root = ""
        self.running = False
        self.stage_hover = False
        self.level = self.level_target = 0.0

        self.skip_version = s.get("skip_version", "")
        self._update_info = None

        self.var_in = tk.StringVar(value=s.get("input", ""))
        self.var_out = tk.StringVar(value=s.get("output", ""))
        self.var_ink = tk.StringVar(value=find_inkscape(s.get("inkscape", "")))
        self.var_sub = tk.BooleanVar(value=s.get("subfolders", False))
        self.var_over = tk.BooleanVar(value=s.get("overwrite", True))
        self.var_text = tk.BooleanVar(value=s.get("text_to_path", True))
        self.var_ps = tk.StringVar(value=str(s.get("ps_level", "3")))
        self.var_jobs = tk.IntVar(value=s.get("jobs", 2))
        self.var_stock = tk.BooleanVar(value=s.get("stock", True))
        self.var_target = tk.DoubleVar(value=s.get("target_mp", 6.0))
        self.var_crop = tk.BooleanVar(value=s.get("area_drawing", True))
        self.var_vecteezy = tk.BooleanVar(value=s.get("vecteezy", True))

        # mode AI ke SVG
        self.mode = "ai" if s.get("mode") == "ai" else "svg"
        self.run_mode = self.mode
        self.var_ai_in = tk.StringVar(value=s.get("ai_input", ""))
        self.var_ai_out = tk.StringVar(value=s.get("ai_output", ""))
        self.var_ai_fit = tk.BooleanVar(value=s.get("ai_fit", True))
        self.var_ai_text = tk.BooleanVar(value=s.get("ai_text_to_path", True))
        self.var_ai_over = tk.BooleanVar(value=s.get("ai_overwrite", True))
        self.var_miri = tk.BooleanVar(value=s.get("miri", False))
        self.var_miri_colors = tk.StringVar(value=str(s.get("miri_colors", 5)))

        self.font_brand = ctk.CTkFont(FONT_HEAD, 19, "bold")
        self.font_stage = ctk.CTkFont(FONT_HEAD, 21, "bold")
        self.font_action = ctk.CTkFont(FONT_HEAD, 16, "bold")
        self.font_body = ctk.CTkFont(FONT_BODY, 13)
        self.font_bold = ctk.CTkFont(FONT_BODY, 13, "bold")
        self.font_small = ctk.CTkFont(FONT_BODY, 12)

        self.build_ui()
        self.setup_dnd()
        self.set_mode(self.mode)
        self.check_inkscape()
        self.bind("<FocusIn>", lambda e: (not self.inkscape_ok()) and self.check_inkscape())
        self.bind("<Control-o>", lambda e: self.pick_in())
        self.bind("<Control-Return>", lambda e: self.running or self.start())
        self.bind("<Escape>", lambda e: self.running and self.stop())
        self.after(100, self.poll_queue)
        self.after(1500, self.check_update)  # cek pembaruan di latar belakang
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---------- settings
    def load_settings(self):
        for path in (SETTINGS_FILE, OLD_SETTINGS_FILE):
            try:
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
            except Exception:  # noqa: BLE001
                continue
        return {}

    def save_settings(self):
        data = {
            "input": self.var_in.get(), "output": self.var_out.get(),
            "inkscape": self.var_ink.get(), "subfolders": self.var_sub.get(),
            "overwrite": self.var_over.get(), "text_to_path": self.var_text.get(),
            "ps_level": self.var_ps.get(), "jobs": self.var_jobs.get(),
            "stock": self.var_stock.get(), "target_mp": self.var_target.get(),
            "area_drawing": self.var_crop.get(), "theme": self.theme_name,
            "skip_version": self.skip_version, "vecteezy": self.var_vecteezy.get(),
            "mode": self.mode, "ai_input": self.var_ai_in.get(),
            "ai_output": self.var_ai_out.get(), "ai_fit": self.var_ai_fit.get(),
            "ai_text_to_path": self.var_ai_text.get(), "ai_overwrite": self.var_ai_over.get(),
            "miri": self.var_miri.get(), "miri_colors": self.var_miri_colors.get(),
        }
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:  # noqa: BLE001
            pass

    # ---------- tema
    def set_icon(self, win):
        try:
            win.iconbitmap(resource_path("icon.ico"))
        except Exception:  # noqa: BLE001
            pass

    def pick(self, pair):
        """Warna untuk widget tk biasa, yang tidak mengenal pasangan terang/gelap."""
        return pair[1 if self.theme_name == "dark" else 0]

    def toggle_theme(self):
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        ctk.set_appearance_mode(self.theme_name)
        self.paint_plain()
        self.save_settings()

    def paint_plain(self):
        for tag, pair in (("ok", OK), ("err", ERR), ("skip", WARN), ("head", INK)):
            self.txt.tag_config(tag, foreground=self.pick(pair))
        self.menu_help.configure(
            bg=self.pick(PANEL), fg=self.pick(INK), activebackground=self.pick(RAISED),
            activeforeground=self.pick(INK), font=(FONT_BODY, 10))

    # ---------- UI
    def quiet_button(self, parent, text, command, **kw):
        opts = dict(height=30, width=20, corner_radius=8, fg_color=RAISED,
                    hover_color=RAISED_HOVER, text_color=INK, text_color_disabled=MUTED,
                    font=self.font_body)
        opts.update(kw)
        return ctk.CTkButton(parent, text=text, command=command, **opts)

    def segments(self, parent, values, command, **kw):
        opts = dict(height=34, corner_radius=9, border_width=3, fg_color=PANEL,
                    selected_color=RAISED, selected_hover_color=RAISED,
                    unselected_color=PANEL, unselected_hover_color=RAISED_HOVER,
                    text_color=INK, text_color_disabled=MUTED, font=self.font_bold)
        opts.update(kw)
        return ctk.CTkSegmentedButton(parent, values=values, command=command, **opts)

    def option(self, parent, title, var, hint="", command=None, extra=None):
        """Satu baris opsi: nama (dan penjelasan) di kiri, sakelar di kanan."""
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=3 if hint else 1)
        sw = ctk.CTkSwitch(row, text="", variable=var, command=command, width=38, height=26,
                           switch_width=36, switch_height=20, onvalue=True, offvalue=False,
                           fg_color=RAISED_HOVER, progress_color=ACCENT,
                           button_color=INK, button_hover_color=INK)
        sw.pack(side="right")
        if extra:
            extra(row).pack(side="right", padx=(0, 12))
        text = ctk.CTkFrame(row, fg_color="transparent")
        text.pack(side="left", fill="x", expand=True)
        labels = [ctk.CTkLabel(text, text=title, font=self.font_body, text_color=INK,
                               height=20, anchor="w")]
        if hint:
            labels.append(ctk.CTkLabel(text, text=hint, font=self.font_small,
                                       text_color=MUTED, height=16, anchor="w"))
        for lb in labels:
            lb.pack(anchor="w")
            lb.bind("<Button-1>", lambda e: sw.toggle())
        return sw

    def number(self, parent, title, control):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=3)
        ctk.CTkLabel(row, text=title, font=self.font_body, text_color=INK, height=26).pack(
            side="left")
        control(row).pack(side="right")

    def build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # ===== kepala
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 12))
        ctk.CTkLabel(head, text="", image=mark_image(28, solid=True)).pack(side="left")
        ctk.CTkLabel(head, text=APP_NAME, font=self.font_brand, text_color=INK).pack(
            side="left", padx=(12, 0))
        self.quiet_button(head, "", self.toggle_theme, image=theme_image(), width=34,
                          height=34, fg_color="transparent").pack(side="right")
        self.btn_help = self.quiet_button(head, "Bantuan", self.open_help, height=34,
                                          fg_color="transparent")
        self.btn_help.pack(side="right", padx=(0, 4))
        self.menu_help = m = tk.Menu(self, tearoff=0, bd=0, relief="flat", activeborderwidth=0)
        m.add_command(label="Cara pakai", command=lambda: self.show_about("Cara pakai"))
        m.add_command(label="Periksa pembaruan", command=lambda: self.check_update(True))
        m.add_command(label="Pilih lokasi Inkscape", command=self.pick_ink)
        m.add_command(label="Unduh Inkscape", command=self.download_inkscape)
        m.add_separator()
        if active_links(DONATE_LINKS) or active_links(SOCIAL_LINKS):
            m.add_command(label="Dukung dan ikuti", command=lambda: self.show_about("Dukung"))
        m.add_command(label="Tentang aplikasi", command=lambda: self.show_about("Tentang"))

        # ===== pemberitahuan pembaruan (baru tampil bila ada versi lebih baru)
        self.banner = ctk.CTkFrame(self, fg_color=PANEL, border_width=1, border_color=ACCENT,
                                   corner_radius=10)
        self.lbl_update = ctk.CTkLabel(self.banner, text="", font=self.font_body, text_color=INK)
        self.lbl_update.pack(side="left", padx=14, pady=8)
        self.quiet_button(self.banner, "Nanti", self.dismiss_update).pack(
            side="right", padx=(0, 10))
        self.quiet_button(self.banner, "Perbarui", self.do_update, fg_color=ACCENT,
                          hover_color=ACCENT_HOVER, text_color=ON_ACCENT,
                          font=self.font_bold).pack(side="right", padx=8)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=2, column=0, sticky="nsew", padx=20)
        body.columnconfigure(0, weight=11, uniform="body")
        body.columnconfigure(1, weight=10, uniform="body")
        body.rowconfigure(0, weight=1)

        # ===== kiri: sumber, tujuan, tombol utama
        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.seg_mode = self.segments(
            left, list(MODES.values()),
            lambda v: self.set_mode(next(k for k, name in MODES.items() if name == v)))
        self.seg_mode.pack(fill="x")

        actions = ctk.CTkFrame(left, fg_color="transparent")
        actions.pack(side="bottom", fill="x")
        self.btn_start = ctk.CTkButton(
            actions, text="", command=self.start, height=48, corner_radius=10,
            fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ON_ACCENT,
            font=self.font_action)
        self.btn_start.pack(side="left", fill="x", expand=True)
        self.btn_stop = self.quiet_button(actions, "Batalkan", self.stop, height=48,
                                          corner_radius=10, font=self.font_action)
        self.btn_open = self.quiet_button(actions, "Buka hasil", self.open_out, height=48,
                                          width=120, corner_radius=10, font=self.font_bold)

        dest = ctk.CTkFrame(left, fg_color="transparent")
        dest.pack(side="bottom", fill="x", pady=10)
        ctk.CTkLabel(dest, text="Simpan ke", font=self.font_body, text_color=MUTED).pack(
            side="left", padx=(4, 10))
        self.btn_pick_out = self.quiet_button(dest, "Ubah", self.pick_out)
        self.btn_pick_out.pack(side="right")
        self.btn_auto_out = self.quiet_button(dest, "Otomatis", self.auto_out)
        self.lbl_out = ctk.CTkLabel(dest, text="", font=self.font_body, text_color=INK,
                                    anchor="w")
        self.lbl_out.pack(side="left", fill="x", expand=True)

        self.stage = ctk.CTkFrame(left, fg_color=PANEL, border_width=1, border_color=LINE,
                                  corner_radius=14)
        self.stage.pack(fill="both", expand=True, pady=(10, 0))
        inner = ctk.CTkFrame(self.stage, fg_color="transparent")
        inner.place(relx=0.5, rely=0.5, anchor="center")
        self.lbl_mark = ctk.CTkLabel(inner, text="", image=mark_image(104))
        self.lbl_mark.pack()
        self.lbl_stage = ctk.CTkLabel(inner, text="", font=self.font_stage, text_color=INK)
        self.lbl_stage.pack(pady=(18, 0))
        self.lbl_stage_sub = ctk.CTkLabel(inner, text="", font=self.font_body, text_color=MUTED)
        self.lbl_stage_sub.pack()
        for w in (self.stage, inner, self.lbl_mark, self.lbl_stage, self.lbl_stage_sub):
            w.bind("<Button-1>", lambda e: self.running or self.pick_in())
            w.bind("<Enter>", lambda e: self.set_stage_hover(True))
            w.bind("<Leave>", lambda e: self.after(30, self.check_stage_leave))

        # ===== kanan: opsi atau hasil
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.seg_view = self.segments(right, ["Opsi", "Hasil"], self.show_view)
        self.seg_view.pack(fill="x")
        panel = ctk.CTkFrame(right, fg_color=PANEL, border_width=1, border_color=LINE,
                             corner_radius=14)
        panel.pack(fill="both", expand=True, pady=(10, 0))
        self.view_opt = ctk.CTkFrame(panel, fg_color="transparent")
        self.view_log = ctk.CTkFrame(panel, fg_color="transparent")
        self.build_options()
        self.build_results()

        # ===== kaki: Inkscape dan versi
        foot = ctk.CTkFrame(self, fg_color="transparent", height=30)
        foot.grid(row=3, column=0, sticky="ew", padx=24, pady=(8, 10))
        self.lbl_ink = ctk.CTkLabel(foot, text="", font=self.font_small, text_color=MUTED)
        self.lbl_ink.pack(side="left")
        self.btn_dl = self.quiet_button(foot, "Unduh Inkscape", self.download_inkscape,
                                        height=26, font=self.font_small)
        self.btn_recheck = self.quiet_button(foot, "Pilih lokasi", self.pick_ink,
                                             height=26, font=self.font_small)
        ctk.CTkLabel(foot, text=f"Versi {APP_VERSION}", font=self.font_small,
                     text_color=MUTED).pack(side="right")
        self.paint_plain()
        self.show_view("Opsi")

    def build_options(self):
        o = self.opt_svg = ctk.CTkFrame(self.view_opt, fg_color="transparent")
        self.option(o, "Ukuran Shutterstock", self.var_stock, "Otomatis antara 4 dan 25 MP",
                    extra=lambda r: Stepper(r, self, self.var_target, 4.5, 24, 0.5, " MP"))
        self.option(o, "Mode Vecteezy", self.var_vecteezy,
                    "Abaikan filter, periksa objek raster")
        self.option(o, "Pangkas kanvas ke ukuran gambar", self.var_crop)
        self.option(o, "Teks jadi kurva", self.var_text)
        self.option(o, "Sertakan subfolder", self.var_sub, command=self.refresh_stage)
        self.option(o, "Timpa EPS yang sudah ada", self.var_over)
        self.number(o, "PostScript level", lambda r: self.segments(
            r, ["2", "3"], None, variable=self.var_ps, height=28, fg_color=RAISED,
            unselected_color=RAISED, selected_color=PANEL, selected_hover_color=PANEL,
            border_width=2))
        self.number(o, "Proses paralel", lambda r: Stepper(r, self, self.var_jobs, 1, 8))

        a = self.opt_ai = ctk.CTkFrame(self.view_opt, fg_color="transparent")
        self.option(a, "Mode MiriCanvas", self.var_miri,
                    "Bersihkan SVG, buat PNG bila tidak cocok", command=self.on_miri)
        self.sw_fit = self.option(a, "Fit to art", self.var_ai_fit,
                                  "Ukuran SVG mengikuti gambar, bukan artboard")
        self.sw_ai_text = self.option(a, "Teks jadi kurva", self.var_ai_text)
        self.option(a, "Timpa hasil yang sudah ada", self.var_ai_over)

        def colors(row):
            self.step_miri = Stepper(row, self, self.var_miri_colors, 1, 30)
            return self.step_miri
        self.number(a, "Maks. warna MiriCanvas", colors)
        self.number(a, "Proses paralel", lambda r: Stepper(r, self, self.var_jobs, 1, 8))

    def build_results(self):
        v = self.view_log
        counts = ctk.CTkFrame(v, fg_color="transparent")
        counts.pack(fill="x")
        self.counts = {}
        for i, (key, label) in enumerate((("ok", "Berhasil"), ("check", "Perlu dicek"),
                                          ("err", "Gagal"), ("skip", "Dilewati"))):
            counts.columnconfigure(i, weight=1, uniform="count")
            cell = ctk.CTkFrame(counts, fg_color="transparent")
            cell.grid(row=0, column=i, sticky="w")
            num = ctk.CTkLabel(cell, text="0", font=self.font_stage, text_color=MUTED, height=26)
            num.pack(anchor="w")
            ctk.CTkLabel(cell, text=label, font=self.font_small, text_color=MUTED,
                         height=16).pack(anchor="w")
            self.counts[key] = num
        self.txt = ctk.CTkTextbox(
            v, fg_color="transparent", text_color=MUTED, font=self.font_small, wrap="word",
            corner_radius=0, border_spacing=0, scrollbar_button_color=RAISED,
            scrollbar_button_hover_color=RAISED_HOVER, height=100)
        self.btn_csv = self.quiet_button(v, "Simpan laporan CSV", self.save_report,
                                         state="disabled")
        self.btn_csv.pack(side="bottom", anchor="w", pady=(8, 0))
        self.txt.pack(fill="both", expand=True, pady=(12, 0))
        self.log("Hasil tiap file muncul di sini saat konversi berjalan.")

    def show_view(self, name):
        self.seg_view.set(name)
        self.view_opt.pack_forget()
        self.view_log.pack_forget()
        (self.view_log if name == "Hasil" else self.view_opt).pack(
            fill="both", expand=True, padx=16, pady=14)

    def open_help(self):
        b = self.btn_help
        self.menu_help.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height() + 4)

    # ---------- kotak besar: sumber file dan progress
    def set_mark(self, level=0.0, hot=False):
        self.lbl_mark.configure(image=mark_image(104, level, hot))

    def set_stage_hover(self, on):
        if self.running or on == self.stage_hover:
            return
        self.stage_hover = on
        self.stage.configure(border_color=ACCENT if on else LINE)
        self.set_mark(self.level, on)

    def check_stage_leave(self):
        """Pindah antar bagian di dalam kotak bukan berarti kursor keluar."""
        x, y = self.winfo_pointerxy()
        s = self.stage
        inside = (0 <= x - s.winfo_rootx() < s.winfo_width()
                  and 0 <= y - s.winfo_rooty() < s.winfo_height())
        if not inside:
            self.set_stage_hover(False)

    def set_stage(self, title, sub, color=INK):
        self.lbl_stage.configure(text=shorten(title, 30), text_color=color)
        self.lbl_stage_sub.configure(text=shorten(sub, 58))

    def refresh_stage(self):
        """Tampilkan sumber yang sedang dipilih dan folder tujuannya."""
        ai = self.mode == "ai"
        src = (self.var_ai_in if ai else self.var_in).get().strip()
        self.out_root = self.resolve_out()
        ready = False
        if ai and os.path.isfile(src):
            self.set_stage(os.path.basename(src), "File siap dipecah. Klik untuk mengganti.")
            ready = True
        elif not ai and os.path.isdir(src):
            try:
                n = len(self.collect_files(src))
            except OSError:
                n = 0
            self.set_stage(os.path.basename(os.path.normpath(src)) or src,
                           f"{n} file SVG siap dikonversi. Klik untuk mengganti." if n
                           else "Tidak ada file SVG di folder ini. Klik untuk mengganti.")
            ready = n > 0
        elif ai:
            self.set_stage("Tarik file .ai ke sini", "atau klik untuk memilih file")
        else:
            self.set_stage("Tarik folder SVG ke sini", "atau klik untuk memilih folder")
        self.level = self.level_target = 0.0
        self.set_mark(0, self.stage_hover)
        self.btn_start.configure(state="normal" if ready else "disabled",
                                 fg_color=ACCENT if ready else RAISED,
                                 text_color_disabled=MUTED)
        self.btn_open.pack_forget()
        custom = (self.var_ai_out if ai else self.var_out).get().strip()
        self.lbl_out.configure(
            text=shorten(custom, 34) if custom else f"Subfolder {self.auto_sub()}")
        if custom:
            self.btn_auto_out.pack(side="right", padx=(0, 6), after=self.btn_pick_out)
        else:
            self.btn_auto_out.pack_forget()

    def auto_sub(self):
        if self.mode == "ai":
            return "MiriCanvas" if self.var_miri.get() else "SVG"
        return "EPS"

    def resolve_out(self):
        if self.mode == "ai":
            src = self.var_ai_in.get().strip()
            return self.var_ai_out.get().strip() or os.path.join(
                os.path.dirname(os.path.abspath(src)), self.auto_sub())
        return self.var_out.get().strip() or os.path.join(self.var_in.get().strip(), "EPS")

    def animate_level(self):
        """Isi logo mengejar progress sebenarnya dengan halus."""
        if not self.running:
            return
        gap = self.level_target - self.level
        if gap > 0.002:
            self.level = min(self.level_target, self.level + max(gap * 0.18, 0.004))
            self.set_mark(self.level)
        self.after(40, self.animate_level)

    def set_mode(self, mode):
        self.mode = mode
        self.seg_mode.set(MODES[mode])
        self.opt_svg.pack_forget()
        self.opt_ai.pack_forget()
        (self.opt_ai if mode == "ai" else self.opt_svg).pack(fill="x")
        self.btn_start.configure(text=START_LABEL[mode])
        self.show_view("Opsi")
        self.on_miri()

    def on_miri(self):
        """Mode MiriCanvas selalu memakai Fit to art dan teks jadi kurva."""
        miri = self.var_miri.get()
        for w in (self.sw_fit, self.sw_ai_text):
            w.configure(state="disabled" if miri else "normal",
                        progress_color=MUTED if miri else ACCENT)
        self.step_miri.enable(miri)
        self.refresh_stage()

    # ---------- helpers
    def log(self, text, tag=None):
        self.txt.configure(state="normal")
        self.txt.insert("end", text + "\n", tag)
        self.txt.see("end")
        self.txt.configure(state="disabled")

    def clear_log(self):
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.configure(state="disabled")

    def check_inkscape(self):
        p = self.var_ink.get()
        if not (p and os.path.isfile(p)):
            p = find_inkscape("")  # coba deteksi ulang (mis. setelah Inkscape diinstal)
            if p:
                self.var_ink.set(p)
        if p and os.path.isfile(p):
            self.lbl_ink.configure(text="Inkscape siap", text_color=MUTED)
            self.btn_dl.pack_forget()
            self.btn_recheck.pack_forget()
            threading.Thread(target=lambda: self.q.put(("ink", inkscape_version(p))),
                             daemon=True).start()
            return
        self.lbl_ink.configure(text="Inkscape belum terpasang. Konversi membutuhkannya.",
                               text_color=ERR)
        self.btn_dl.pack(side="left", padx=(12, 6))
        self.btn_recheck.pack(side="left")

    def inkscape_ok(self):
        p = self.var_ink.get().strip()
        return bool(p) and os.path.isfile(p)

    def download_inkscape(self):
        webbrowser.open(INKSCAPE_URL)
        messagebox.showinfo(
            APP_NAME,
            "Halaman unduhan Inkscape dibuka di browser.\n\n"
            "1. Pilih Windows, lalu unduh installer versi 1.x.\n"
            "2. Pasang Inkscape.\n"
            "3. Kembali ke aplikasi ini. Inkscape akan terdeteksi otomatis.")

    # ---------- pembaruan
    def check_update(self, manual=False):
        if not update_enabled():
            if manual:
                messagebox.showinfo(
                    APP_NAME, "Alamat GitHub untuk pembaruan belum diisi.\n\n"
                              "Isi GITHUB_REPO di aktype_artconverter.py terlebih dahulu.")
            return

        def work():
            try:
                self.q.put(("update", manual, fetch_latest_release(GITHUB_REPO), ""))
            except Exception as e:  # noqa: BLE001
                self.q.put(("update", manual, None, str(e)))

        threading.Thread(target=work, daemon=True).start()

    def on_update_result(self, manual, info, err):
        if info is None:
            if manual:
                messagebox.showwarning(
                    APP_NAME, "Tidak bisa memeriksa pembaruan. Pastikan internet aktif, "
                              f"lalu coba lagi.\n\n{err}")
            return
        if parse_version(info["version"]) > parse_version(APP_VERSION):
            if not manual and info["version"] == self.skip_version:
                return
            self.show_update_banner(info)
        elif manual:
            messagebox.showinfo(APP_NAME, f"Anda sudah memakai versi terbaru ({APP_VERSION}).")

    def show_update_banner(self, info):
        self._update_info = info
        text = f"Versi {info['version']} tersedia."
        first = info["notes"].splitlines()[0].strip() if info["notes"] else ""
        if first:
            text += f" {first[:70]}"
        self.lbl_update.configure(text=text)
        self.banner.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 12))

    def do_update(self):
        if self._update_info:
            open_link(self._update_info["download"])

    def dismiss_update(self):
        if self._update_info:
            self.skip_version = self._update_info["version"]
            self.save_settings()
        self.banner.grid_forget()

    # ---------- dialog Tentang
    def show_about(self, tab="Tentang"):
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title(f"Tentang {APP_NAME}")
        win.transient(self)
        win.resizable(False, False)
        self.set_icon(win)

        head = ctk.CTkFrame(win, fg_color="transparent")
        head.pack(fill="x", padx=22, pady=(20, 12))
        ctk.CTkLabel(head, text="", image=mark_image(44, solid=True)).pack(side="left")
        names = ctk.CTkFrame(head, fg_color="transparent")
        names.pack(side="left", padx=16)
        ctk.CTkLabel(names, text=APP_NAME, font=self.font_stage, text_color=INK,
                     height=26).pack(anchor="w")
        ctk.CTkLabel(names, text=f"Versi {APP_VERSION}", font=self.font_small,
                     text_color=MUTED, height=18).pack(anchor="w")

        box = ctk.CTkFrame(win, fg_color=PANEL, border_width=1, border_color=LINE,
                           corner_radius=14, width=560, height=330)
        box.pack_propagate(False)
        pages = {}
        for name, body in (("Tentang", ABOUT_TEXT), ("Cara pakai", HELP_TEXT),
                           ("Lisensi", LICENSE_TEXT)):
            t = ctk.CTkTextbox(box, fg_color="transparent", text_color=INK, font=self.font_body,
                               wrap="word", scrollbar_button_color=RAISED,
                               scrollbar_button_hover_color=RAISED_HOVER)
            t.insert("1.0", body)
            t.configure(state="disabled")
            pages[name] = t
        donate, social = active_links(DONATE_LINKS), active_links(SOCIAL_LINKS)
        if donate or social:
            f = pages["Dukung"] = ctk.CTkFrame(box, fg_color="transparent")
            for text, links, main in ((DONATE_MESSAGE, donate, True),
                                      ("Ikuti dan hubungi saya:", social, False)):
                if not links:
                    continue
                ctk.CTkLabel(f, text=text, font=self.font_body, text_color=INK,
                             wraplength=510, justify="left").pack(anchor="w", pady=(4, 10))
                row = ctk.CTkFrame(f, fg_color="transparent")
                row.pack(anchor="w", pady=(0, 18))
                style = dict(fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ON_ACCENT,
                             font=self.font_bold) if main else {}
                for i, (label, url) in enumerate(links):
                    self.quiet_button(row, label, lambda u=url: open_link(u), width=110,
                                      **style).grid(row=i // 4, column=i % 4,
                                                    padx=(0, 8), pady=4)

        def show(name):
            for page in pages.values():
                page.pack_forget()
            pages[name].pack(fill="both", expand=True, padx=16, pady=14)
            seg.set(name)

        seg = self.segments(win, list(pages), show)
        seg.pack(fill="x", padx=22)
        box.pack(padx=22, pady=10)
        show(tab if tab in pages else "Tentang")
        self.quiet_button(win, "Tutup", win.destroy, width=90, height=34).pack(
            anchor="e", padx=22, pady=(0, 18))

        win.bind("<Escape>", lambda e: win.destroy())
        win.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - win.winfo_reqwidth()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - win.winfo_reqheight()) // 2
        win.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        win.after(60, lambda: win.winfo_exists() and (win.grab_set(), win.focus_set()))

    # ---------- drag & drop
    def setup_dnd(self):
        if not self.has_dnd:
            return
        for w in (self, self.stage):
            w.drop_target_register(DND_FILES)
            w.dnd_bind("<<Drop>>", self.on_drop_in)
            w.dnd_bind("<<DropEnter>>", lambda e: self.set_stage_hover(True))
            w.dnd_bind("<<DropLeave>>", lambda e: self.set_stage_hover(False))

    def on_drop_in(self, event):
        self.set_stage_hover(False)
        if self.running:
            return
        items = self.tk.splitlist(event.data)
        if not items:
            return
        ai = [p for p in items if p.lower().endswith(".ai") and os.path.isfile(p)]
        if ai:
            self.var_ai_in.set(os.path.normpath(ai[0]))
            self.set_mode("ai")
            if ai[1:]:
                self.lbl_stage_sub.configure(
                    text=f"{len(ai) - 1} file lain diabaikan: satu file .ai per proses.")
            return
        path = items[0]  # folder langsung, atau folder induk dari file yang ditarik
        self.var_in.set(os.path.normpath(path if os.path.isdir(path) else os.path.dirname(path)))
        self.set_mode("svg")

    def pick_in(self):
        if self.running:
            return
        if self.mode == "ai":
            p = filedialog.askopenfilename(
                title="Pilih file Adobe Illustrator",
                filetypes=[("Adobe Illustrator", "*.ai"), ("Semua file", "*.*")])
            var = self.var_ai_in
        else:
            p = filedialog.askdirectory(title="Pilih folder berisi SVG")
            var = self.var_in
        if p:
            var.set(os.path.normpath(p))
            self.refresh_stage()

    def pick_out(self):
        ai = self.mode == "ai"
        d = filedialog.askdirectory(title=f"Pilih folder tujuan {'SVG' if ai else 'EPS'}")
        if d:
            (self.var_ai_out if ai else self.var_out).set(os.path.normpath(d))
            self.refresh_stage()

    def auto_out(self):
        (self.var_ai_out if self.mode == "ai" else self.var_out).set("")
        self.refresh_stage()

    def pick_ink(self):
        f = filedialog.askopenfilename(
            title="Pilih inkscape.com / inkscape.exe",
            filetypes=[("Inkscape", "inkscape.com inkscape.exe"), ("Semua file", "*.*")])
        if f:
            self.var_ink.set(f)
            self.check_inkscape()

    def collect_files(self, root):
        files = []
        if self.var_sub.get():
            for dp, dn, fn in os.walk(root):
                # lewati folder output otomatis agar tidak ikut terproses
                dn[:] = [d for d in dn if os.path.join(dp, d) != self.out_root]
                files += [os.path.join(dp, f) for f in fn if f.lower().endswith(".svg")]
        else:
            files = [os.path.join(root, f) for f in os.listdir(root)
                     if f.lower().endswith(".svg") and os.path.isfile(os.path.join(root, f))]
        return sorted(files)

    # ---------- run
    def start(self):
        ai = self.mode == "ai"
        in_root = self.var_in.get().strip()
        ai_file = self.var_ai_in.get().strip()
        ink = self.var_ink.get().strip()
        if ai and not os.path.isfile(ai_file):
            messagebox.showwarning(APP_NAME, "Pilih file .ai terlebih dahulu.")
            return
        if not ai and not os.path.isdir(in_root):
            messagebox.showwarning(APP_NAME, "Pilih folder SVG terlebih dahulu.")
            return
        if not os.path.isfile(ink):
            if messagebox.askyesno(
                    APP_NAME, "Inkscape belum terpasang di PC ini.\n\n"
                              "Buka halaman unduhan Inkscape sekarang?"):
                self.download_inkscape()
            return

        self.out_root = self.resolve_out()
        if ai:
            self.start_ai(ink, ai_file)
            return
        files = self.collect_files(in_root)
        if not files:
            messagebox.showinfo(APP_NAME, "Tidak ada file .svg di folder tersebut.")
            return

        self.reset_run(len(files))
        self.log(f"{self.total} file, disimpan ke {self.out_root}")
        self.set_running(True)
        self.set_stage("0%", f"0 dari {self.total} file")

        opts = {"overwrite": self.var_over.get(), "text_to_path": self.var_text.get(),
                "ps_level": self.var_ps.get(),
                "stock": self.var_stock.get(), "area_drawing": self.var_crop.get(),
                "target_mp": float(self.var_target.get() or 6.0),
                "ignore_filters": self.var_vecteezy.get(),
                "check_raster": self.var_vecteezy.get()}
        self.launch(self.run_all, ink, in_root, files, opts)

    def launch(self, func, *args):
        jobs = max(1, min(8, int(self.var_jobs.get() or 1)))
        self.t_start = time.time()
        self.worker = threading.Thread(target=func, args=(*args, jobs), daemon=True)
        self.worker.start()

    def reset_run(self, total):
        """Siapkan log, progress, dan hasil untuk proses baru."""
        self.save_settings()
        self.run_mode = self.mode
        self.results.clear()
        self.total, self.done = total, 0
        self.stop_event.clear()
        self.level = self.level_target = 0.0
        self.set_mark()
        self.clear_log()
        self.paint_counts()

    def start_ai(self, ink, src):
        miri = self.var_miri.get()
        if miri and miricanvas is None:
            messagebox.showerror(APP_NAME, "Modul picosvg belum terpasang (pip install picosvg).")
            return
        self.reset_run(0)
        opts = {"fit": self.var_ai_fit.get(), "text_to_path": self.var_ai_text.get(),
                "overwrite": self.var_ai_over.get(), "miri": miri,
                "max_colors": int(self.var_miri_colors.get())}
        self.log(f"{os.path.basename(src)}, disimpan ke {self.out_root}")
        self.set_running(True)
        self.set_stage("Membaca artboard", os.path.basename(src))
        self.launch(self.run_ai, ink, src, self.out_root, opts)

    def run_ai(self, ink, src, out_dir, opts, jobs):
        tmp = tempfile.mkdtemp(prefix="aktype_ai_")
        try:
            pages = split_ai(src, tmp)
            self.q.put(("total", len(pages)))
            opts["font_strategy"] = inkscape_supports(ink, AI_FONT_FLAG)
            if not opts["font_strategy"]:
                self.q.put(("note", "Inkscape ini versi lama. Pakai 1.3 ke atas agar bentuk huruf "
                                    "persis dan layer tersembunyi tidak ikut diekspor."))

            def task(job):
                pdf, dst = job
                if opts["miri"]:
                    status, msg, dt, dst = convert_artboard_miri(
                        ink, pdf, dst, opts, self.stop_event)
                else:
                    status, msg, dt = convert_artboard(ink, pdf, dst, opts, self.stop_event)
                self.q.put(("item", os.path.basename(dst), dst, status, msg, dt))

            with ThreadPoolExecutor(max_workers=jobs) as ex:
                list(ex.map(task, zip(pages, ai_output_paths(src, out_dir, len(pages)))))
            self.q.put(("done",))
        except Exception as e:  # noqa: BLE001
            self.q.put(("failed", str(e)))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def run_all(self, ink, in_root, files, opts, jobs):
        if opts.get("ignore_filters") and not inkscape_supports(ink, "--export-ignore-filters"):
            opts["ignore_filters"] = False
            self.q.put(("note", "Inkscape ini tidak mengenal --export-ignore-filters (pakai "
                                "Inkscape 1.x terbaru). Filter TIDAK diabaikan, tetapi hasil "
                                "tetap diperiksa dari objek raster."))

        def task(src):
            rel = os.path.relpath(src, in_root)
            dst = os.path.join(self.out_root, os.path.splitext(rel)[0] + ".eps")
            status, msg, dt = convert_one(ink, src, dst, opts, self.stop_event)
            self.q.put(("item", rel, dst, status, msg, dt))

        with ThreadPoolExecutor(max_workers=jobs) as ex:
            list(ex.map(task, files))
        self.q.put(("done",))

    def poll_queue(self):
        try:
            while True:
                m = self.q.get_nowait()
                if m[0] == "item":
                    _, rel, dst, status, msg, dt = m
                    self.results.append((rel, dst, status, msg, round(dt, 2)))
                    self.done += 1
                    tag = {"BERHASIL": "ok", "GAGAL": "err"}.get(status, "skip")
                    extra = ("" if status == "BERHASIL" and self.run_mode == "svg"
                             else f": {msg}")
                    self.log(f"[{status}] {rel}{extra}", tag)
                    self.paint_counts()
                    self.level_target = self.done / self.total
                    self.set_stage(f"{self.done * 100 // self.total}%",
                                   f"{self.done} dari {self.total} file")
                elif m[0] == "total":
                    self.total = m[1]
                    self.log(f"{self.total} artboard ditemukan.")
                    self.set_stage("0%", f"0 dari {self.total} file")
                elif m[0] == "failed":
                    self.log(m[1], "err")
                    self.set_running(False)
                    self.set_mark()
                    self.set_stage("Konversi gagal", "Penjelasannya ada di Hasil", ERR)
                    messagebox.showerror(APP_NAME, m[1])
                elif m[0] == "note":
                    self.log(m[1], "skip")
                elif m[0] == "ink":
                    ver = re.search(r"\d+(\.\d+)+", m[1])
                    if ver and self.inkscape_ok():
                        self.lbl_ink.configure(text=f"Inkscape {ver.group(0)} siap")
                elif m[0] == "update":
                    self.on_update_result(m[1], m[2], m[3])
                elif m[0] == "done":
                    self.finish()
        except queue.Empty:
            pass
        self.after(100, self.poll_queue)

    def tally(self):
        n = {"ok": 0, "check": 0, "err": 0, "skip": 0}
        for r in self.results:
            n[{"BERHASIL": "ok", "GAGAL": "err", "RASTER": "check", "CEK": "check",
               "PNG": "check"}.get(r[2], "skip")] += 1
        return n

    def paint_counts(self):
        colors = {"ok": OK, "check": WARN, "err": ERR, "skip": INK}
        for key, value in self.tally().items():
            self.counts[key].configure(text=str(value),
                                       text_color=colors[key] if value else MUTED)

    def finish(self):
        n = self.tally()
        dur = time.time() - self.t_start
        for status, text in (
                ("RASTER", "berisi raster dan akan ditolak Vecteezy."),
                ("CEK", "disederhanakan. Bandingkan dengan versi PNG-nya."),
                ("PNG", "hanya jadi PNG. Kirim sebagai elemen PNG.")):
            count = sum(1 for r in self.results if r[2] == status)
            if count:
                self.log(f"{count} file {text}", "skip")
        self.log(f"Selesai dalam {dur:.1f} detik.".replace(".", ",", 1), "head")
        self.set_running(False)
        cancelled = self.stop_event.is_set()
        self.level = self.level_target
        self.set_mark(self.level)
        rest = [f"{n[k]} {label}" for k, label in (
            ("check", "perlu dicek"), ("err", "gagal"), ("skip", "dilewati")) if n[k]]
        self.set_stage("Dibatalkan" if cancelled else f"{n['ok']} file berhasil",
                       ", ".join(rest).capitalize() if rest else "Semua file selesai dikonversi")
        self.btn_open.pack(side="left", padx=(8, 0))
        self.btn_csv.configure(state="normal")
        self.auto_report()
        self.bell()

    def auto_report(self):
        try:
            os.makedirs(self.out_root, exist_ok=True)
            name = datetime.now().strftime("laporan_konversi_%Y%m%d_%H%M%S.csv")
            self.write_csv(os.path.join(self.out_root, name))
            self.log(f"Laporan: {name}")
        except Exception:  # noqa: BLE001
            pass

    def write_csv(self, path):
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow([*(("Artboard", "File SVG") if self.run_mode == "ai"
                          else ("File SVG", "File EPS")), "Status", "Keterangan", "Durasi (detik)"])
            w.writerows(self.results)

    def save_report(self):
        p = filedialog.asksaveasfilename(defaultextension=".csv",
                                         filetypes=[("CSV", "*.csv")],
                                         initialfile="laporan_konversi.csv")
        if p:
            self.write_csv(p)

    def stop(self):
        self.stop_event.set()
        self.btn_stop.configure(state="disabled")
        self.log("Membatalkan. Menunggu file yang sedang diproses.", "skip")

    def set_running(self, running):
        self.running = running
        state = "disabled" if running else "normal"
        self.seg_mode.configure(state=state)
        self.btn_pick_out.configure(state=state)
        self.btn_auto_out.configure(state=state)
        if running:
            self.stage_hover = False
            self.stage.configure(border_color=LINE)
            self.btn_open.pack_forget()
            self.btn_start.pack_forget()
            self.btn_stop.configure(state="normal")
            self.btn_stop.pack(side="left", fill="x", expand=True)
            self.btn_csv.configure(state="disabled")
            self.show_view("Hasil")
            self.animate_level()
        else:
            self.btn_stop.pack_forget()
            self.btn_start.pack(side="left", fill="x", expand=True)

    def open_out(self):
        if os.path.isdir(self.out_root):
            if os.name == "nt":
                os.startfile(self.out_root)  # noqa: S606
            else:
                subprocess.Popen(["xdg-open", self.out_root])

    def on_close(self):
        if self.running:
            if not messagebox.askyesno(APP_NAME, "Konversi masih berjalan. Keluar?"):
                return
            self.stop_event.set()
        self.save_settings()
        self.destroy()


def self_test(src, out_dir):
    """Uji tanpa jendela, dipakai saat build: ubah satu .ai dengan mode biasa dan MiriCanvas."""
    ink, tmp, lines, stop = find_inkscape(), tempfile.mkdtemp(), [], threading.Event()
    opts = {"fit": True, "text_to_path": True, "overwrite": True, "max_colors": 5,
            "font_strategy": inkscape_supports(ink, AI_FONT_FLAG)}
    pages = split_ai(src, tmp)
    for sub, func in (("SVG", convert_artboard), ("MiriCanvas", convert_artboard_miri)):
        for pdf, dst in zip(pages, ai_output_paths(src, os.path.join(out_dir, sub), len(pages))):
            status, msg = func(ink, pdf, dst, opts, stop)[:2]
            lines.append(f"{sub}\t{os.path.basename(dst)}\t{status}\t{msg}")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "hasil.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return 1 if any("\tGAGAL\t" in line for line in lines) else 0


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--self-test":
        sys.exit(self_test(sys.argv[2], sys.argv[3]))
    App().mainloop()
