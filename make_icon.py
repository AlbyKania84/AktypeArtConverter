"""Membuat icon.ico dan icon.png dari logo Aktype (python make_icon.py). Butuh Pillow."""
from aktype_logo import app_icon

sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
frames = [app_icon(s) for s in sizes]
frames[-1].save("icon.ico", sizes=[(s, s) for s in sizes], append_images=frames[:-1])
app_icon(256).save("icon.png")
print("icon.ico dan icon.png dibuat")
