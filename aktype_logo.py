"""Logo Aktype, digambar dari titik vektor aslinya (kanvas 1024 x 1024). Butuh Pillow."""
from PIL import Image, ImageChops, ImageDraw, ImageFilter

BODY = (
    [(512, 176), (561, 262), (356.5, 616), (602, 616), (651.5, 702), (208.5, 702)],
    [(678, 176), (776.5, 176), (644.5, 406), (815, 702), (716.5, 702), (546, 406)],
)
TRIANGLE = [(513.5, 462), (569.5, 560), (457.5, 560)]
BOX = (208.5, 176, 815, 702)          # batas logo pada kanvas asli
ASPECT = (BOX[2] - BOX[0]) / (BOX[3] - BOX[1])
SS = 4                                # digambar lebih besar lalu diperkecil agar tepinya halus


def _mask(size, polygons, scale, dx, dy):
    m = Image.new("L", (size[0] * SS, size[1] * SS), 0)
    d = ImageDraw.Draw(m)
    for poly in polygons:
        d.polygon([((x * scale + dx) * SS, (y * scale + dy) * SS) for x, y in poly], fill=255)
    return m.resize(size, Image.LANCZOS)


def mark(height, body, triangle, fill=None, level=0.0):
    """Logo tanpa latar. Bila `fill` diisi, badan logo terisi warna itu dari bawah
    setinggi `level` (0-1); dipakai sebagai penunjuk progress."""
    scale = height / (BOX[3] - BOX[1])
    size = (round(height * ASPECT), height)
    dx, dy = -BOX[0] * scale, -BOX[1] * scale
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    shape = _mask(size, BODY, scale, dx, dy)
    img.paste(Image.new("RGBA", size, body), (0, 0), shape)
    if fill and level > 0:
        part = Image.new("L", size, 0)
        top = round(height * (1 - min(level, 1.0)))
        ImageDraw.Draw(part).rectangle((0, top, size[0], height), fill=255)
        img.paste(Image.new("RGBA", size, fill), (0, 0), ImageChops.multiply(shape, part))
    img.paste(Image.new("RGBA", size, triangle), (0, 0), _mask(size, [TRIANGLE], scale, dx, dy))
    return img


def app_icon(size):
    """Ikon aplikasi: logo putih dengan segitiga merah di atas petak gelap."""
    tile = Image.new("L", (size * SS, size * SS), 0)
    ImageDraw.Draw(tile).rounded_rectangle(
        (0, 0, size * SS - 1, size * SS - 1), radius=round(size * SS * 0.21), fill=255)
    tile = tile.resize((size, size), Image.LANCZOS)
    # ukuran kecil: logo dibuat lebih besar supaya tetap terbaca di taskbar
    width = size * (0.80 if size <= 32 else 0.74 if size <= 64 else 0.68)
    scale = width / (BOX[2] - BOX[0])
    dx = (size - width) / 2 - BOX[0] * scale
    dy = (size - (BOX[3] - BOX[1]) * scale) / 2 - BOX[1] * scale
    img = Image.new("RGBA", (size, size), "#07060E")
    body = _mask((size, size), BODY, scale, dx, dy)
    tri = _mask((size, size), [TRIANGLE], scale, dx, dy)
    if size >= 48:
        for color, shape in (("#2EF2FF", body), ("#FF2338", tri)):
            glow = shape.filter(ImageFilter.GaussianBlur(size * 0.014)).point(lambda v: v * 6 // 10)
            img.paste(Image.new("RGBA", (size, size), color), (0, 0), glow)
    img.paste(Image.new("RGBA", (size, size), "#FFFFFF"), (0, 0), body)
    img.paste(Image.new("RGBA", (size, size), "#FF2338"), (0, 0), tri)
    img.putalpha(tile)
    return img
