# -*- coding: utf-8 -*-
"""生成 App 图标：深色底 + 六条曲线 + 「六大指数」气质的抽象图形"""
import os
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'docs')
S = 512
SS = 4                      # 超采样倍数
W = S * SS

BG1 = (11, 14, 20)
COLORS = ['#F2C14E', '#5B9BFF', '#B983FF', '#3DD6A8', '#FF7A59', '#FF5C8A']
CURVES = [
    # (起始y比例, 结束y比例, 振幅, 相位, 颜色索引)
    (0.80, 0.30, 0.10, 0.00, 0),
    (0.70, 0.62, 0.16, 1.10, 1),
    (0.55, 0.58, 0.08, 2.20, 2),
    (0.48, 0.50, 0.06, 3.00, 3),
    (0.62, 0.26, 0.09, 0.70, 4),
    (0.66, 0.18, 0.11, 1.70, 5),
]


def hex2rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


img = Image.new('RGB', (W, W), BG1)
d = ImageDraw.Draw(img)

# 背景微光
for i in range(60):
    a = i / 60.0
    r = int(W * (0.75 - a * 0.25))
    col = (int(11 + 16 * a), int(14 + 20 * a), int(20 + 30 * a))
    d.ellipse([W // 2 - r, int(W * 0.42) - r, W // 2 + r, int(W * 0.42) + r], fill=col)

# 六条曲线
import math
N = 220
for y0, y1, amp, ph, ci in CURVES:
    rgb = hex2rgb(COLORS[ci])
    pts = []
    for i in range(N + 1):
        t = i / N
        x = W * (0.10 + 0.80 * t)
        base = y0 + (y1 - y0) * (t ** 0.85)
        wob = amp * math.sin(t * 9.0 + ph) * (0.35 + 0.65 * t)
        y = W * (base + wob)
        pts.append((x, y))
    d.line(pts, fill=rgb, width=int(W * 0.016), joint='curve')

# 底部基线（基期=100 的隐喻：一条水平起跑线）
d.line([(W * 0.10, W * 0.855), (W * 0.90, W * 0.855)],
       fill=(38, 48, 66), width=max(1, int(W * 0.006)))

img = img.resize((S, S), Image.LANCZOS)
img.save(os.path.join(OUT, 'icon-512.png'), 'PNG', optimize=True)
img.resize((192, 192), Image.LANCZOS).save(os.path.join(OUT, 'icon-192.png'), 'PNG', optimize=True)
img.resize((180, 180), Image.LANCZOS).save(os.path.join(OUT, 'apple-touch-icon.png'), 'PNG', optimize=True)
print('icons written', S, '512/192/180')
