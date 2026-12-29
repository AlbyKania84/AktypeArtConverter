"""
Menyesuaikan SVG dengan syarat elemen SVG MiriCanvas (DesignHub).

Syarat resmi yang dipakai (https://miricanvas-designhub.zendesk.com):
- hanya bidang (fill): tanpa garis/stroke, teks, clipping mask, dan pattern
- tanpa gradasi dan gambar bitmap (keduanya diminta dikirim sebagai PNG)
- warna sedikit (disarankan maksimal 5), tanpa #FFFFFF dan #353840
- maksimal 150 KB dan 6000 px, artboard pas dengan gambar
- PNG: sisi pendek minimal 700 px, sisi panjang maksimal 9800 px, minimal 120 dpi
"""
import math
import re
import struct
import zlib

from lxml import etree
from picosvg.svg import SVG
from picosvg.svg_pathops import path_area, union
from picosvg.svg_types import SVGPath

MAX_KB = 150
MAX_PX = 6000
DEFAULT_COLORS = 5
PNG_MIN_SIDE, PNG_MAX_SIDE, PNG_TARGET_SIDE, PNG_DPI = 700, 9800, 2000, 300
# warna yang sama dengan latar editor MiriCanvas -> pengganti yang hampir sama
FORBIDDEN = {(255, 255, 255): (250, 250, 250), (0x35, 0x38, 0x40): (0x30, 0x33, 0x3b)}
SIMILAR = 8.0      # jarak warna (Delta E) yang dianggap "warna mirip"
NOTICEABLE = 15.0  # perubahan warna sebesar ini terlihat jelas

SVG_NS = "http://www.w3.org/2000/svg"
HREF = "{http://www.w3.org/1999/xlink}href"
_NAMED = {"black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
          "lime": (0, 255, 0), "blue": (0, 0, 255), "gray": (128, 128, 128)}


class NotSuitable(Exception):
    """Gambar tidak bisa dijadikan SVG yang memenuhi syarat; pesannya berisi alasan."""


# ------------------------------------------------------------------ util
def _name(el):
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def _style(el):
    out = {}
    for part in (el.get("style") or "").split(";"):
        key, sep, val = part.partition(":")
        if sep:
            out[key.strip()] = val.strip()
    return out


def _prop(el, name, default=None):
    return _style(el).get(name, el.get(name, default))


def parse_color(text):
    text = (text or "").strip().lower()
    if text in _NAMED:
        return _NAMED[text]
    m = re.match(r"#([0-9a-f]{3}|[0-9a-f]{6})(?![0-9a-f])", text)
    if m:
        h = m.group(1)
        h = "".join(c * 2 for c in h) if len(h) == 3 else h
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.match(r"rgb\(([^)]+)\)", text)
    if m:
        vals = [v.strip() for v in m.group(1).replace(",", " ").split()]
        if len(vals) >= 3:
            return tuple(min(255, max(0, round(float(v[:-1]) * 2.55 if v.endswith("%")
                                               else float(v)))) for v in vals[:3])
    return None


def to_hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def _lab(rgb):
    lin = [(c / 255 / 12.92) if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4
           for c in rgb]
    x = (0.4124 * lin[0] + 0.3576 * lin[1] + 0.1805 * lin[2]) / 0.9505
    y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    z = (0.0193 * lin[0] + 0.1192 * lin[1] + 0.9505 * lin[2]) / 1.089
    f = [t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116 for t in (x, y, z)]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def color_distance(a, b):
    return math.dist(_lab(a), _lab(b))


# ------------------------------------------------------------------ gradasi
def _gradient_stops(grad, by_id):
    for _ in range(10):
        stops = [s for s in grad if _name(s) == "stop"]
        if stops:
            return stops
        ref = by_id.get((grad.get(HREF) or grad.get("href") or "").lstrip("#"))
        if ref is None:
            break
        grad = ref
    return []


def _average_gradient(grad, by_id):
    """Warna dan opacity rata-rata gradasi, dibobot menurut panjang tiap bagian."""
    pts, last = [], 0.0
    for s in _gradient_stops(grad, by_id):
        off = str(s.get("offset", "0")).strip()
        off = float(off[:-1]) / 100 if off.endswith("%") else float(off or 0)
        last = max(last, min(1.0, off))
        pts.append((last, parse_color(_prop(s, "stop-color", "#000")) or (0, 0, 0),
                    float(_prop(s, "stop-opacity", "1"))))
    if not pts:
        return None
    pts = [(0.0, *pts[0][1:])] + pts + [(1.0, *pts[-1][1:])]
    total, alpha = [0.0, 0.0, 0.0], 0.0
    for (o1, c1, a1), (o2, c2, a2) in zip(pts, pts[1:]):
        w = o2 - o1
        alpha += w * (a1 + a2) / 2
        for i in range(3):
            total[i] += w * (c1[i] * a1 + c2[i] * a2) / 2
    if alpha <= 0.001:
        return (0, 0, 0), 0.0
    return tuple(min(255, round(t / alpha)) for t in total), alpha


def _flatten_gradients(root):
    by_id = {el.get("id"): el for el in root.iter() if isinstance(el.tag, str) and el.get("id")}
    changed = False
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        style = _style(el)
        for prop in ("fill", "stroke"):
            m = re.match(r"url\(['\"]?#([^)'\"]+)['\"]?\)", style.get(prop, el.get(prop, "")))
            if not m:
                continue
            ref = by_id.get(m.group(1))
            if ref is None or _name(ref) not in ("linearGradient", "radialGradient"):
                raise NotSuitable("memakai pattern")
            avg = _average_gradient(ref, by_id)
            if avg is None:
                raise NotSuitable("gradasi tidak terbaca")
            old = float(_prop(el, prop + "-opacity", "1"))
            style[prop] = to_hex(avg[0])
            style[prop + "-opacity"] = f"{old * avg[1]:.3g}"
            changed = True
        if changed and style:
            el.set("style", ";".join(f"{k}:{v}" for k, v in style.items()))
    return changed


# ------------------------------------------------------------------ warna
def reduce_colors(areas, limit):
    """areas: {rgb: luas}. Gabungkan warna mirip, lalu batasi jumlahnya.
    Return {rgb_lama: rgb_baru}; tiap kelompok memakai warna yang areanya terbesar."""
    groups = [{"rgb": c, "area": a, "from": [c]} for c, a in areas.items()]

    def closest():
        best = None
        for i, a in enumerate(groups):
            for j in range(i + 1, len(groups)):
                d = color_distance(a["rgb"], groups[j]["rgb"])
                if best is None or d < best[0]:
                    best = (d, i, j)
        return best

    while len(groups) > 1:
        d, i, j = closest()
        if d > SIMILAR and len(groups) <= limit:
            break
        b, a = groups.pop(j), groups.pop(i)
        big = a if a["area"] >= b["area"] else b
        groups.append({"rgb": big["rgb"], "area": a["area"] + b["area"],
                       "from": a["from"] + b["from"]})
    return {old: g["rgb"] for g in groups for old in g["from"]}


def _merge_neighbours(tree):
    """Satukan bidang sewarna yang berurutan, agar tidak ada celah tipis di antaranya."""
    tag = f"{{{SVG_NS}}}path"
    for parent in [e for e in tree.iter() if isinstance(e.tag, str) and _name(e) != "path"]:
        run = []
        for el in [*parent, None]:
            plain = (el is not None and el.tag == tag
                     and not set(el.attrib) - {"id", "d", "fill"})
            if plain and (not run or run[0].get("fill") == el.get("fill")):
                run.append(el)
                continue
            if len(run) > 1:
                merged = SVGPath.from_commands(union(
                    [SVGPath(d=p.get("d")).as_cmd_seq() for p in run], ["nonzero"] * len(run)))
                run[0].set("d", merged.d)
                for p in run[1:]:
                    parent.remove(p)
            run = [el] if plain else []


# ------------------------------------------------------------------ utama
def _clean(root):
    """Buang data editor, dan tolak isi yang memang harus menjadi PNG."""
    used = {re.sub(r"^.*#|['\")]+$", "", v) for el in root.iter() if isinstance(el.tag, str)
            for v in [_prop(el, "mask", ""), _prop(el, "filter", "")] if "url(" in v}
    if used:
        kinds = {_name(e) for e in root.iter() if isinstance(e.tag, str) and e.get("id") in used}
        if "filter" in kinds:
            raise NotSuitable("memakai efek (blur/bayangan)")
        raise NotSuitable("memakai mask atau gradasi transparan")
    for el in list(root.iter()):
        if not isinstance(el.tag, str):
            if el.getparent() is not None:
                el.getparent().remove(el)
            continue
        name = _name(el)
        if name == "image":
            raise NotSuitable("berisi gambar bitmap")
        if name in ("text", "tspan", "flowRoot"):
            raise NotSuitable("berisi teks yang belum menjadi kurva")
        if etree.QName(el).namespace != SVG_NS or name in ("metadata", "title", "desc"):
            if el.getparent() is not None:
                el.getparent().remove(el)
            continue
        for key in list(el.attrib):
            if (key.startswith("{") and key != HREF) or key.startswith("aria-"):
                del el.attrib[key]
        style = _style(el)
        for key in [k for k in style if k.startswith("-")]:
            del style[key]
        if style:
            el.set("style", ";".join(f"{k}:{v}" for k, v in style.items()))


def make_svg(src, dst, max_colors=DEFAULT_COLORS):
    """Tulis versi MiriCanvas dari src ke dst. Return dict laporan, atau NotSuitable."""
    root = etree.parse(src, etree.XMLParser(huge_tree=True, resolve_entities=False)).getroot()
    _clean(root)
    numbers = sum(len(re.findall(r"\d+(?:\.\d+)?", el.get("d") or "")) for el in root.iter())
    if numbers * 2 > MAX_KB * 1000:  # tiap angka minimal 2 byte: pasti melewati batas
        raise NotSuitable(f"terlalu rumit untuk batas {MAX_KB} KB")
    gradients = _flatten_gradients(root)
    width, height = float(root.get("width")), float(root.get("height"))

    try:  # stroke -> bidang, clipping mask dipotong sungguhan, transform dihitung
        pico = SVG.fromstring(etree.tostring(root).decode()).topicosvg()
    except Exception as e:  # noqa: BLE001
        raise NotSuitable(f"bentuknya terlalu rumit untuk disederhanakan ({e})") from e

    vb = pico.view_box()
    long_side = max(vb.w, vb.h) or 1
    digits = min(4, max(0, math.ceil(math.log10(20000 / long_side))))

    out = etree.fromstring(pico.tostring().encode())
    for d in out.findall(f"{{{SVG_NS}}}defs"):
        out.remove(d)
    paths = list(out.iter(f"{{{SVG_NS}}}path"))
    if not paths:
        raise NotSuitable("tidak ada bentuk vektor")

    def opacity(el):
        val = 1.0
        while el is not None:
            val *= float(el.get("opacity", 1)) * float(el.get("fill-opacity", 1))
            el = el.getparent()
        return val

    # hitam/putih transparan adalah bayangan/kilau yang diizinkan, tidak dihitung sebagai warna
    areas, colors = {}, []
    shapes = [s for s in pico.shapes()]
    for k, p in enumerate(paths):
        rgb = parse_color(p.get("fill", "#000000")) or (0, 0, 0)
        shade = opacity(p) < 0.999 and rgb in ((0, 0, 0), (255, 255, 255))
        colors.append((rgb, shade))
        if not shade:
            area = 1.0
            if k < len(shapes):
                try:
                    area = abs(path_area(shapes[k].as_cmd_seq(), "nonzero"))
                except Exception:  # noqa: BLE001 - luas hanya untuk memilih warna utama
                    pass
            areas[rgb] = areas.get(rgb, 0) + area
    mapping = reduce_colors(areas, max(1, int(max_colors)))
    shift = max((color_distance(a, b) for a, b in mapping.items()), default=0)

    for p, (rgb, shade) in zip(paths, colors):
        new = rgb if shade else mapping[rgb]
        p.set("fill", to_hex(new if shade else FORBIDDEN.get(new, new)))
    _merge_neighbours(out)

    scale = min(1.0, MAX_PX / max(width, height))
    final = etree.Element(
        f"{{{SVG_NS}}}svg", nsmap={None: SVG_NS}, width=f"{width * scale:g}",
        height=f"{height * scale:g}", viewBox=out.get("viewBox"), version="1.1")
    etree.SubElement(final, f"{{{SVG_NS}}}g").extend(list(out))
    etree.cleanup_namespaces(final)
    full = {p: p.get("d") for p in final.iter(f"{{{SVG_NS}}}path")}

    def render(nd):
        for p, d in full.items():
            p.attrib.pop("id", None)
            p.set("d", SVGPath(d=d).round_floats(nd).d)
        return etree.tostring(final, xml_declaration=True, encoding="UTF-8")

    data = render(digits)
    if len(data) > MAX_KB * 1000 and digits > 0:  # kurangi ketelitian satu angka
        data = render(digits - 1)
    if len(data) > MAX_KB * 1000:
        raise NotSuitable(f"terlalu rumit ({len(data) / 1000:.0f} KB, batasnya {MAX_KB} KB)")
    with open(dst, "wb") as f:
        f.write(data)
    return {"kb": len(data) / 1000, "before": len(areas),
            "after": len(set(mapping.values())), "gradients": gradients,
            "changed": gradients or shift > NOTICEABLE}


def png_scale(width, height):
    """Pembesaran agar PNG memenuhi batas ukuran. Return (skala, memenuhi_syarat)."""
    short, long_ = min(width, height), max(width, height)
    scale = min(PNG_TARGET_SIDE / short, PNG_MAX_SIDE / long_)
    return scale, short * scale >= PNG_MIN_SIDE


def replace_forbidden_colors(text):
    for old, new in FORBIDDEN.items():
        text = re.sub(to_hex(old) + r"(?![0-9a-f])", to_hex(new), text, flags=re.I)
    return text


def set_png_dpi(path, dpi=PNG_DPI):
    with open(path, "rb") as f:
        data = f.read()
    body = b"pHYs" + struct.pack(">IIB", *(round(dpi / 0.0254),) * 2, 1)
    chunk = struct.pack(">I", 9) + body + struct.pack(">I", zlib.crc32(body))
    out, pos = [data[:8]], 8
    while pos < len(data):
        size = struct.unpack(">I", data[pos:pos + 4])[0] + 12
        kind = data[pos + 4:pos + 8]
        if kind != b"pHYs":
            out.append(data[pos:pos + size])
        if kind == b"IHDR":
            out.append(chunk)
        pos += size
    with open(path, "wb") as f:
        f.write(b"".join(out))
