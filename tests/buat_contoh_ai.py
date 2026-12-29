"""Membuat contoh.ai (PDF multi-halaman seperti file .ai) untuk uji otomatis saat build.
Perlu: pip install reportlab pillow"""
import math
import os
import random

from PIL import Image
from reportlab.lib.colors import HexColor, blue, red
from reportlab.pdfgen import canvas

HERE = os.path.dirname(os.path.abspath(__file__))
c = canvas.Canvas(os.path.join(HERE, "contoh.ai"), pageCompression=1, invariant=1)


def page(w, h, draw):
    c.setPageSize((w, h))
    draw()
    c.showPage()


def flower():  # stroke putus-putus, warna mirip, clipping mask, kilau transparan, lubang
    greens = ["#2e7d32", "#2f8034", "#307e33"]
    c.setStrokeColor(HexColor(greens[0])); c.setLineWidth(14); c.setLineCap(1)
    c.bezier(300, 80, 280, 160, 320, 220, 300, 300)
    for i in range(8):
        a = i * math.pi / 4
        c.setFillColor(HexColor(["#e53935", "#e63a36"][i % 2]))
        c.circle(300 + 70 * math.cos(a), 320 + 70 * math.sin(a), 42, stroke=0, fill=1)
    c.setFillColor(HexColor("#ffb300")); c.circle(300, 320, 50, stroke=0, fill=1)
    c.setFillColor(HexColor("#ffffff"), alpha=0.4); c.circle(285, 335, 16, stroke=0, fill=1)
    c.setStrokeColor(HexColor("#5d4037"), alpha=1); c.setLineWidth(5); c.setDash(14, 8)
    c.circle(300, 320, 135, stroke=1, fill=0); c.setDash()
    c.saveState()
    p = c.beginPath(); p.circle(180, 140, 40); c.clipPath(p, stroke=0)
    for k in range(6):
        c.setFillColor(HexColor(greens[1] if k % 2 else greens[2]), alpha=1)
        c.rect(130 + 18 * k, 90, 18, 100, stroke=0, fill=1)
    c.restoreState()


def gradient():
    p = c.beginPath(); p.circle(200, 200, 90); c.saveState(); c.clipPath(p, stroke=0)
    c.linearGradient(110, 110, 290, 290, (red, blue)); c.restoreState()


def bitmap():
    c.drawInlineImage(Image.new("RGB", (30, 30), (9, 200, 90)), 50, 50, 120, 120)


def forbidden():
    c.setFillColor(HexColor("#353840")); c.rect(60, 60, 200, 200, stroke=0, fill=1)
    c.setFillColor(HexColor("#ffffff")); c.circle(160, 160, 60, stroke=0, fill=1)


def rainbow():
    for i in range(12):
        c.setFillColor(HexColor("#%02x%02x%02x" % tuple(
            int(127 + 127 * math.sin(i * 0.55 + k * 2.1)) for k in range(3))))
        c.rect(40 + i * 26, 60, 26, 60 + 12 * i, stroke=0, fill=1)


def huge():
    random.seed(1); c.setFillColor(HexColor("#1565c0"))
    for _ in range(4000):
        c.circle(random.uniform(20, 480), random.uniform(20, 480), 2, stroke=0, fill=1)


for args in ((600, 600, flower), (400, 400, gradient), (300, 300, bitmap), (320, 320, forbidden),
             (400, 400, rainbow), (500, 500, huge), (200, 200, lambda: None)):
    page(*args)
c.save()
