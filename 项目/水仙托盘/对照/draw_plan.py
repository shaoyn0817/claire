# -*- coding: utf-8 -*-
"""S2 scheme drawings for 水仙托盘. Not a print file."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent
FONT = "C:/Windows/Fonts/msyh.ttc"
FONTB = "C:/Windows/Fonts/msyhbd.ttc"

L, W = 260.0, 160.0
DEPTH = 33.0
BOTTOM = 2.8
WALL = 2.8
HEIGHT = DEPTH + BOTTOM  # 35.8 ≈ 36
LIP = 2.0
GROOVE = 0.8
FLOOR_L, FLOOR_W = 228.0, 128.0


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONTB if bold else FONT, size)


def octagon(cx, cy, length, width, cut):
    hx, hy = length / 2.0, width / 2.0
    c = min(cut, hx - 2, hy - 2)
    return [
        (cx - hx + c, cy - hy),
        (cx + hx - c, cy - hy),
        (cx + hx, cy - hy + c),
        (cx + hx, cy + hy - c),
        (cx + hx - c, cy + hy),
        (cx - hx + c, cy + hy),
        (cx - hx, cy + hy - c),
        (cx - hx, cy - hy + c),
    ]


def poly(draw, pts, fill=None, outline=None, width=2):
    draw.polygon(pts, fill=fill)
    if outline:
        draw.line(list(pts) + [pts[0]], fill=outline, width=width, joint="curve")


def hdim(draw, x0, x1, y, text, fnt, fill=(30, 36, 44)):
    draw.line((x0, y, x1, y), fill=fill, width=2)
    draw.line((x0, y - 8, x0, y + 8), fill=fill, width=2)
    draw.line((x1, y - 8, x1, y + 8), fill=fill, width=2)
    tw = draw.textlength(text, font=fnt)
    cx = (x0 + x1) / 2
    draw.rectangle((cx - tw / 2 - 8, y - 34, cx + tw / 2 + 8, y - 8), fill=(255, 255, 255))
    draw.text((cx, y - 21), text, font=fnt, fill=fill, anchor="mm")


def vdim(draw, x, y0, y1, text, fnt, fill=(30, 36, 44), left=True):
    ya, yb = min(y0, y1), max(y0, y1)
    draw.line((x, ya, x, yb), fill=fill, width=2)
    draw.line((x - 8, ya, x + 8, ya), fill=fill, width=2)
    draw.line((x - 8, yb, x + 8, yb), fill=fill, width=2)
    if left:
        draw.text((x - 12, (ya + yb) / 2), text, font=fnt, fill=fill, anchor="rm")
    else:
        draw.text((x + 12, (ya + yb) / 2), text, font=fnt, fill=fill, anchor="lm")


def sheet_main() -> Image.Image:
    im = Image.new("RGB", (2400, 1680), (246, 245, 241))
    d = ImageDraw.Draw(im)
    title, h2, body, small, dim = font(44, True), font(30, True), font(24), font(20), font(24, True)

    d.text((56, 32), "水仙托盘   方案确认    还没建模", font=title, fill=(24, 38, 54))
    d.text(
        (56, 92),
        "外形跟参考盘；高度改矮，水盖住水仙球底部。深蓝半透明料，中间纹做浅。",
        font=body,
        fill=(70, 78, 88),
    )

    d.rounded_rectangle((40, 150, 1180, 1120), radius=18, fill=(255, 255, 255), outline=(214, 210, 202), width=2)
    d.text((70, 172), "俯视", font=h2, fill=(24, 38, 54))

    sc = 2.85
    cx, cy = 600, 620
    outer = octagon(cx, cy, L * sc, W * sc, 46 * sc)
    rim = octagon(cx, cy, 254.4 * sc, 154.4 * sc, 42 * sc)
    floor = octagon(cx, cy, FLOOR_L * sc, FLOOR_W * sc, 36 * sc)
    rings = [
        octagon(cx, cy, 198 * sc, 106 * sc, 32 * sc),
        octagon(cx, cy, 164 * sc, 84 * sc, 26 * sc),
        octagon(cx, cy, 128 * sc, 60 * sc, 20 * sc),
    ]
    poly(d, outer, fill=(42, 74, 118), outline=(20, 36, 60), width=4)
    poly(d, rim, fill=(86, 126, 172), outline=(32, 56, 90), width=3)
    poly(d, floor, fill=(132, 170, 206), outline=(40, 70, 108), width=3)
    for ring in rings:
        d.line(ring + [ring[0]], fill=(28, 52, 86), width=3, joint="curve")

    left, right = cx - L * sc / 2, cx + L * sc / 2
    top, bot = cy - W * sc / 2, cy + W * sc / 2
    hdim(d, left, right, bot + 70, "长 260 mm", dim)
    vdim(d, right + 70, top, bot, "宽 160 mm", dim, left=False)

    d.text((70, 1048), "中间 3 圈浅八角线，深 0.8 mm。中心底平整，放水仙球。", font=small, fill=(70, 78, 88))
    d.text((70, 1080), "整件一体，没有孔，没有接缝。", font=small, fill=(70, 78, 88))

    d.rounded_rectangle((1210, 150, 2360, 1120), radius=18, fill=(255, 255, 255), outline=(214, 210, 202), width=2)
    d.text((1240, 172), "长向剖面", font=h2, fill=(24, 38, 54))
    d.text((1400, 180), "按真实比例画，所以看起来是浅盘", font=small, fill=(110, 116, 124))

    sx = 3.15
    sy = 3.15
    ox, oy = 1360, 620

    def P(x_mm, y_mm):
        return (ox + x_mm * sx, oy - y_mm * sy)

    bot_L = FLOOR_L + 2 * WALL
    inset = (L - bot_L) / 2.0

    outer_mm = [
        (inset, 0),
        (L - inset, 0),
        (L, HEIGHT - 6),
        (L, HEIGHT),
        (L - 10, HEIGHT),
        (L - 10, HEIGHT - LIP),
        (10, HEIGHT - LIP),
        (10, HEIGHT),
        (0, HEIGHT),
        (0, HEIGHT - 6),
    ]
    body_pts = [P(x, y) for x, y in outer_mm]
    d.polygon(body_pts, fill=(58, 96, 144))
    d.line(body_pts + [body_pts[0]], fill=(20, 36, 60), width=3)

    water_y = BOTTOM + 22
    water = [
        P(inset + WALL, BOTTOM),
        P(L - inset - WALL, BOTTOM),
        P(L - 16, water_y),
        P(16, water_y),
    ]
    d.polygon(water, fill=(176, 212, 232))
    d.line([P(18, water_y), P(L - 18, water_y)], fill=(50, 110, 150), width=2)

    # bulb ~45 mm, sits on floor, top above rim, water covers base
    bx, by_floor = P(L / 2, BOTTOM)
    bulb_w, bulb_h = 46 * sx, 52 * sy
    bulb_bottom = by_floor - 1
    bulb_top = bulb_bottom - bulb_h
    d.ellipse((bx - bulb_w / 2, bulb_top, bx + bulb_w / 2, bulb_bottom), fill=(232, 214, 170), outline=(120, 90, 40), width=2)
    d.polygon([(bx - 10, bulb_top + 10), (bx, bulb_top - 14), (bx + 10, bulb_top + 10)], fill=(232, 214, 170), outline=(120, 90, 40))
    d.text((bx, bulb_top - 28), "水仙球", font=small, fill=(90, 64, 24), anchor="mm")
    d.text((P(58, water_y)[0], P(0, HEIGHT)[1] - 28), "水面盖住球底", font=small, fill=(24, 70, 110), anchor="mm")

    cav = [
        P(10 + WALL, HEIGHT - LIP),
        P(inset + WALL, BOTTOM),
        P(L - inset - WALL, BOTTOM),
        P(L - 10 - WALL, HEIGHT - LIP),
    ]
    d.line(cav, fill=(20, 36, 60), width=3)

    vdim(d, P(0, 0)[0] - 58, P(0, HEIGHT - LIP)[1], P(0, BOTTOM)[1], "内深 33", dim, left=True)
    vdim(d, P(L, 0)[0] + 70, P(0, HEIGHT)[1], P(0, 0)[1], "总高 36", dim, left=False)
    hdim(d, P(0, 0)[0], P(L, 0)[0], oy + 58, "长 260 mm", dim)

    # zoom: bottom closed layers
    zx0, zy0, zx1, zy1 = 1280, 760, 1680, 1020
    d.rounded_rectangle((zx0, zy0, zx1, zy1), radius=12, fill=(248, 250, 252), outline=(180, 188, 196), width=2)
    d.text((zx0 + 16, zy0 + 14), "盘底放大", font=small, fill=(24, 38, 54))
    d.rectangle((zx0 + 40, zy0 + 70, zx1 - 40, zy0 + 150), fill=(176, 212, 232), outline=(50, 110, 150))
    d.rectangle((zx0 + 40, zy0 + 150, zx1 - 40, zy0 + 198), fill=(58, 96, 144), outline=(20, 36, 60), width=2)
    for i in range(1, 6):
        yy = zy0 + 150 + i * 8
        d.line((zx0 + 44, yy, zx1 - 44, yy), fill=(90, 130, 170), width=1)
    d.text((zx0 + 200, zy0 + 108), "水", font=small, fill=(24, 70, 110), anchor="mm")
    d.text((zx0 + 200, zy0 + 174), "封闭实层 2.8 mm", font=small, fill=(255, 255, 255), anchor="mm")
    d.text((zx0 + 16, zy0 + 214), "层缝被实层堵住，水停在盘里。", font=small, fill=(70, 78, 88))

    d.text((1720, 800), "壁厚 2.8 mm", font=small, fill=(24, 38, 54))
    d.text((1720, 836), "口沿上翻 2 mm", font=small, fill=(24, 38, 54))
    d.text((1720, 872), "两边慢慢斜上去", font=small, fill=(24, 38, 54))
    d.text((1720, 908), "球顶高出盘沿", font=small, fill=(24, 38, 54))
    d.text((1720, 944), "只泡球底和根", font=small, fill=(24, 38, 54))

    d.text((1240, 1048), "平底浅盘，总高约 36 mm，落在你说的 3 到 4 厘米里。", font=small, fill=(70, 78, 88))
    d.text((1240, 1080), "底不是厚墩。2.8 mm 封闭实层是为了挡住打印层缝渗水。", font=small, fill=(70, 78, 88))

    d.rounded_rectangle((40, 1150, 2360, 1630), radius=18, fill=(255, 255, 255), outline=(214, 210, 202), width=2)
    d.text((70, 1172), "这版按你刚说的改", font=h2, fill=(24, 38, 54))
    notes = [
        "1. 外形仍是 260 × 160 mm 长八角。你不要这么高，所以上一版 70 mm 内深作废。",
        "2. 总高约 36 mm，内深 33 mm。水盖住水仙球底部和根，不把整颗球泡进去。",
        "3. 底是平的，两边慢慢斜上去，口沿再微微上翻。中间仍是浅线，避免深蓝叠色发黑。",
        "4. 底不用做成厚实心块。但打印层缝会渗水，所以底要打成封闭实层，厚约 2.8 mm。",
        "5. 整件一体，不打孔、不分件。底朝下平放。确认这张图后才建模。",
    ]
    y = 1230
    for line in notes:
        d.text((70, y), line, font=body, fill=(40, 46, 54))
        y += 70
    return im


def sheet_diff() -> Image.Image:
    im = Image.new("RGB", (2100, 1320), (246, 245, 241))
    d = ImageDraw.Draw(im)
    title, h2, body, small = font(40, True), font(26, True), font(24), font(20)
    d.text((56, 32), "水仙托盘   和原作差在哪里", font=title, fill=(24, 38, 54))
    d.text((56, 90), "原作是玻璃浅果盘。这只改成半透明打印件，用来盛水养水仙。", font=body, fill=(70, 78, 88))

    rows = [
        ("项目", "原作 流云八角长盘", "这版方案", "怎么处理"),
        ("长 × 宽", "260 × 160 mm", "260 × 160 mm", "保留"),
        ("外形", "长八角船形，口沿外翻", "同样长八角，口沿微微上翻", "保留"),
        ("底和壁", "玻璃浅盘，略有弧面", "平底，两边慢慢斜上去", "按你说的改"),
        ("高度", "页面没写，看图是浅盘", "总高约 36 mm，内深 33 mm", "按你说的 3 到 4 厘米"),
        ("中间纹", "多层同心八角厚台阶", "3 圈浅线，深 0.8 mm", "有意改浅，避免半透明叠色发黑"),
        ("材质", "玻璃，透明或磨砂", "深蓝半透明打印料", "打印做不出真玻璃"),
        ("结构", "一体玻璃盘", "一体打印，底是封闭实层", "为了不漏水，不是厚墩"),
        ("用途", "果盘 / 摆盘", "阳台水培水仙", "水盖住球底"),
    ]
    x0, y0 = 50, 160
    cols = [240, 540, 580, 600]
    header_h, row_h = 74, 108
    d.rectangle((x0, y0, x0 + sum(cols), y0 + header_h), fill=(36, 62, 98))
    x = x0
    for w, text in zip(cols, rows[0]):
        d.text((x + 20, y0 + header_h / 2), text, font=h2, fill=(255, 255, 255), anchor="lm")
        x += w
    for r, row in enumerate(rows[1:]):
        y = y0 + header_h + r * row_h
        bg = (255, 255, 255) if r % 2 == 0 else (236, 241, 246)
        d.rectangle((x0, y, x0 + sum(cols), y + row_h), fill=bg, outline=(214, 210, 202))
        x = x0
        for w, text in zip(cols, row):
            d.text((x + 20, y + row_h / 2), text, font=body, fill=(36, 42, 50), anchor="lm")
            x += w
    d.text((56, 1248), "确认这张表和尺寸图后，再建模。现在不出打印文件。", font=small, fill=(70, 78, 88))
    return im


def main():
    p1 = OUT / "确认示意图.jpg"
    p2 = OUT / "方案_和原作差异.jpg"
    sheet_main().save(p1, quality=93)
    sheet_diff().save(p2, quality=93)
    print(p1)
    print(p2)


if __name__ == "__main__":
    main()
