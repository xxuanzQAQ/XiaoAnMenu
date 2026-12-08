"""以守岸人星海玻璃拟态风格渲染小岸功能菜单。"""

from __future__ import annotations

import math
from typing import List, Tuple
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from gsuid_core.pool import to_thread
from gsuid_core.utils.fonts.fonts import core_font
from gsuid_core.utils.image.convert import convert_img_sync

from ..version import XiaoAnMenu_version
from .registry import MenuItem, MenuCategory

TEXT_MAIN = (248, 250, 252)
TEXT_SUB = (148, 163, 184)
TEXT_MUTED = (100, 116, 139)
TEXT_BANNER_SUB = (203, 213, 225)

PAD_X = 54
CARD_W = 416
CARD_H = 128
CARD_RADIUS = 22
GAP_X = 22
GAP_Y = 20

HEADER_H = 310
TOP_PADDING = 34
CAT_HEADER_H = 56
CAT_BOTTOM_GAP = 16
SECTION_GAP = 36
FOOTER_H = 78

ICON_BOX = 82
ICON_RADIUS = 20

TEX_DIR = Path(__file__).parent / "texture2d"
SHOREKEEPER_BG_PATH = TEX_DIR / "shorekeeper_bg.webp"
FALLBACK_BANNER_PATH = TEX_DIR / "banner.jpg"

CATEGORY_ACCENTS: dict[str, Tuple[int, int, int]] = {
    "games": (56, 189, 248),     # 星海青蓝
    "ai_tools": (45, 212, 191),  # 荧光青绿
    "fun": (244, 114, 182),      # 柔粉
    "other": (148, 163, 184),    # 银灰
}
DEFAULT_ACCENTS: List[Tuple[int, int, int]] = [
    (56, 189, 248),
    (45, 212, 191),
    (244, 114, 182),
    (167, 139, 250),
]


def _fit_text(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> str:
    if font.getlength(text) <= max_width:
        return text
    trimmed = text
    while trimmed and font.getlength(trimmed + "…") > max_width:
        trimmed = trimmed[:-1]
    return f"{trimmed}…" if trimmed else "…"


def _rounded_mask(size: Tuple[int, int], radius: int, scale: int = 2) -> Image.Image:
    sw, sh = size[0] * scale, size[1] * scale
    mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, sw - 1, sh - 1],
        radius=radius * scale,
        fill=255,
    )
    return mask.resize(size, Image.Resampling.LANCZOS)


def _create_backdrop(w: int, h: int) -> Image.Image:
    """生成深海星夜渐变底图 + 柔和光晕 + 细微星点。"""
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    top = np.array([9.0, 17.0, 30.0], dtype=np.float32)
    mid = np.array([13.0, 26.0, 46.0], dtype=np.float32)
    bot = np.array([8.0, 15.0, 28.0], dtype=np.float32)

    rgb = np.where(
        y[:, :, None] < 0.45,
        top + (mid - top) * (y[:, :, None] / 0.45),
        mid + (bot - mid) * ((y[:, :, None] - 0.45) / 0.55),
    )
    arr = np.broadcast_to(rgb, (h, w, 3)).astype(np.uint8).copy()
    canvas = Image.fromarray(arr, mode="RGB").convert("RGBA")

    # 柔和环境光晕
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([int(w * 0.55), -180, w + 260, 480], fill=(14, 165, 233, 36))
    gd.ellipse([-260, int(h * 0.28), int(w * 0.45), int(h * 0.72)], fill=(79, 70, 229, 24))
    gd.ellipse([int(w * 0.42), int(h * 0.65), w + 220, h + 180], fill=(20, 184, 166, 22))
    glow = glow.filter(ImageFilter.GaussianBlur(110))
    canvas = Image.alpha_composite(canvas, glow)

    # 细微星尘点缀（确定性分布）
    stars = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stars)
    rng = np.random.default_rng(1505)
    star_count = max(48, (w * h) // 42000)
    xs = rng.integers(24, w - 24, size=star_count)
    ys = rng.integers(20, h - 20, size=star_count)
    for idx in range(star_count):
        sx, sy = int(xs[idx]), int(ys[idx])
        alpha = int(rng.integers(35, 115))
        r = 1 if idx % 4 else 2
        color = (186, 230, 253, alpha) if idx % 5 else (253, 230, 138, alpha)
        sd.ellipse([sx - r, sy - r, sx + r, sy + r], fill=color)
    canvas = Image.alpha_composite(canvas, stars)
    return canvas


def _paste_shorekeeper_header(canvas: Image.Image, w: int) -> None:
    """在顶部右侧柔和融入手守岸人星海插画，并绘制底部分割流光。"""
    src_path = SHOREKEEPER_BG_PATH if SHOREKEEPER_BG_PATH.is_file() else FALLBACK_BANNER_PATH
    if src_path.is_file():
        art = Image.open(src_path).convert("RGBA")
        # 优先截取右侧及中景区域（人物与星海蝴蝶）
        target_h = HEADER_H
        scale = max(target_h / art.height, (w * 0.56) / art.width)
        nw, nh = int(art.width * scale), int(art.height * scale)
        art = art.resize((nw, nh), Image.Resampling.LANCZOS)
        # 竖向取偏上构图以保留人物上半身与头纱
        crop_y = max(0, min(nh - target_h, int((nh - target_h) * 0.22)))
        crop_x = max(0, nw - min(nw, int(w * 0.68)))
        art = art.crop((crop_x, crop_y, crop_x + min(nw, int(w * 0.68)), crop_y + target_h))

        aw, ah = art.size
        # 平滑水平 + 底部渐隐遮罩
        x_grad = np.linspace(0.0, 1.0, aw, dtype=np.float32) ** 1.45
        y_grad = np.ones(ah, dtype=np.float32)
        fade_rows = 46
        y_grad[-fade_rows:] = np.linspace(1.0, 0.0, fade_rows, dtype=np.float32)
        mask_arr = np.clip((y_grad[:, None] * x_grad[None, :]) * 0.62 * 255.0, 0, 255).astype(np.uint8)
        art_alpha = np.array(art.getchannel("A"), dtype=np.uint16)
        combined = ((art_alpha * mask_arr) // 255).astype(np.uint8)
        art.putalpha(Image.fromarray(combined, mode="L"))
        canvas.paste(art, (w - aw, 0), art)

    # 顶部底部分割流光线（青蓝 -> 淡金 -> 透明）
    line = Image.new("RGBA", (w, 3), (0, 0, 0, 0))
    line_arr = np.zeros((3, w, 4), dtype=np.uint8)
    t = np.linspace(0.0, 1.0, w, dtype=np.float32)
    s = np.clip(np.sin(t * math.pi), 0.0, 1.0)
    alpha = (s ** 0.75) * 190.0
    # 颜色从青蓝渐变到星金再回到青蓝
    r = 56 + (253 - 56) * s
    g = 189 + (230 - 189) * s
    b = 248 + (138 - 248) * s
    line_arr[:, :, 0] = r.astype(np.uint8)
    line_arr[:, :, 1] = g.astype(np.uint8)
    line_arr[:, :, 2] = b.astype(np.uint8)
    line_arr[:, :, 3] = alpha.astype(np.uint8)
    line = Image.fromarray(line_arr, mode="RGBA")
    canvas.paste(line, (0, HEADER_H - 2), line)


def _draw_pill(
    canvas: Image.Image,
    pos: Tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, int, int, int],
    border: Tuple[int, int, int, int],
    text_color: Tuple[int, int, int],
    pad_x: int = 16,
    height: int = 38,
    dot_color: Tuple[int, int, int] | None = None,
) -> int:
    """绘制高分辨率抗锯齿胶囊标签，返回实际宽度。"""
    text_w = int(math.ceil(font.getlength(text)))
    dot_space = 18 if dot_color is not None else 0
    pw = pad_x * 2 + dot_space + text_w
    ph = height

    scale = 2
    pill = Image.new("RGBA", (pw * scale, ph * scale), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pill)
    pd.rounded_rectangle(
        [0, 0, pw * scale - 1, ph * scale - 1],
        radius=(ph * scale) // 2,
        fill=fill,
        outline=border,
        width=2,
    )
    if dot_color is not None:
        cx = (pad_x + 5) * scale
        cy = (ph * scale) // 2
        r = 5 * scale
        pd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*dot_color, 255))

    pill_1x = pill.resize((pw, ph), Image.Resampling.LANCZOS)
    canvas.paste(pill_1x, pos, pill_1x)

    draw = ImageDraw.Draw(canvas)
    draw.text(
        (pos[0] + pad_x + dot_space, pos[1] + ph // 2),
        text,
        fill=text_color,
        font=font,
        anchor="lm",
    )
    return pw


def _prepare_card_icon(
    icon: Image.Image,
    squircle_mask: Image.Image,
    rim_overlay: Image.Image,
) -> Image.Image:
    """统一把任意比例/透明度的图标规整为抗锯齿圆角方形图标。"""
    src = icon.convert("RGBA")
    if src.width != src.height:
        side = max(src.width, src.height)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(src, ((side - src.width) // 2, (side - src.height) // 2), src)
        src = square

    resized = src.resize((ICON_BOX, ICON_BOX), Image.Resampling.LANCZOS)
    # 若透明图标主体偏暗（如深色文字透明LOGO），自动切换浅色冰蓝磨砂托底
    arr = np.array(resized, dtype=np.float32)
    alpha_mask = arr[:, :, 3] > 32
    has_transparency = bool(np.any(arr[:, :, 3] < 220))
    if has_transparency and np.any(alpha_mask):
        lum = (
            0.299 * arr[:, :, 0][alpha_mask]
            + 0.587 * arr[:, :, 1][alpha_mask]
            + 0.114 * arr[:, :, 2][alpha_mask]
        ).mean()
        bg_color = (224, 234, 246, 245) if lum < 90 else (12, 22, 38, 240)
    else:
        bg_color = (12, 22, 38, 240)

    tile = Image.new("RGBA", (ICON_BOX, ICON_BOX), bg_color)
    tile = Image.alpha_composite(tile, resized)
    tile.putalpha(squircle_mask)
    tile = Image.alpha_composite(tile, rim_overlay)
    return tile


def _build_card_template(accent: Tuple[int, int, int]) -> tuple[Image.Image, Image.Image]:
    """生成 2x 抗锯齿玻璃拟态卡片底板与柔和阴影。"""
    shadow_pad = 16
    sw, sh = (CARD_W + shadow_pad * 2) * 2, (CARD_H + shadow_pad * 2) * 2
    shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle(
        [
            shadow_pad * 2,
            (shadow_pad + 5) * 2,
            (shadow_pad + CARD_W) * 2 - 1,
            (shadow_pad + CARD_H + 5) * 2 - 1,
        ],
        radius=CARD_RADIUS * 2,
        fill=(2, 6, 14, 130),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    shadow_1x = shadow.resize((CARD_W + shadow_pad * 2, CARD_H + shadow_pad * 2), Image.Resampling.LANCZOS)

    cw, ch = CARD_W * 2, CARD_H * 2
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle(
        [0, 0, cw - 1, ch - 1],
        radius=CARD_RADIUS * 2,
        fill=(18, 30, 50, 218),
        outline=(148, 163, 184, 44),
        width=3,
    )

    # 卡片左上角极淡分类主题微光
    tint = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    td = ImageDraw.Draw(tint)
    td.ellipse([-60, -80, 280, 180], fill=(*accent, 26))
    tint = tint.filter(ImageFilter.GaussianBlur(48))
    tint_mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(tint_mask).rounded_rectangle([2, 2, cw - 3, ch - 3], radius=CARD_RADIUS * 2, fill=255)
    tint.putalpha(
        Image.fromarray(
            ((np.array(tint.getchannel("A"), dtype=np.uint16) * np.array(tint_mask, dtype=np.uint16)) // 255).astype(np.uint8),
            mode="L",
        )
    )
    card = Image.alpha_composite(card, tint)

    # 顶部高光细线
    highlight = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    hd = ImageDraw.Draw(highlight)
    hd.line([(CARD_RADIUS * 2, 3), (cw - CARD_RADIUS * 2, 3)], fill=(255, 255, 255, 32), width=2)
    card = Image.alpha_composite(card, highlight)

    card_1x = card.resize((CARD_W, CARD_H), Image.Resampling.LANCZOS)
    return shadow_1x, card_1x


def _build_icon_overlays() -> tuple[Image.Image, Image.Image]:
    squircle_mask = _rounded_mask((ICON_BOX, ICON_BOX), ICON_RADIUS, scale=2)
    rim = Image.new("RGBA", (ICON_BOX * 2, ICON_BOX * 2), (0, 0, 0, 0))
    ImageDraw.Draw(rim).rounded_rectangle(
        [1, 1, ICON_BOX * 2 - 2, ICON_BOX * 2 - 2],
        radius=ICON_RADIUS * 2,
        outline=(255, 255, 255, 42),
        width=3,
    )
    rim_1x = rim.resize((ICON_BOX, ICON_BOX), Image.Resampling.LANCZOS)
    return squircle_mask, rim_1x


def _prepare_header_icon(plugin_icon: Image.Image) -> Image.Image:
    size = 148
    icon = plugin_icon.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    # 如果传入的是无透明通道的方图，自动裁圆避免生硬直角
    alpha_extrema = icon.getchannel("A").getextrema()
    if alpha_extrema[0] >= 250:
        mask = Image.new("L", (size * 2, size * 2), 0)
        ImageDraw.Draw(mask).ellipse([2, 2, size * 2 - 3, size * 2 - 3], fill=255)
        icon.putalpha(mask.resize((size, size), Image.Resampling.LANCZOS))
    return icon


@to_thread
def _render_menu(
    categories: List[MenuCategory],
    title: str,
    subtitle: str,
    plugin_icon: Image.Image,
    column: int,
) -> bytes:
    column = max(2, min(column, 6))
    if not categories:
        categories = [
            MenuCategory(
                key="other",
                name="暂无",
                desc="没有可收录的帮助入口",
                data=[MenuItem(name="帮助", desc="插件都还没注册帮助", icon=plugin_icon)],
            )
        ]

    w = PAD_X * 2 + column * CARD_W + (column - 1) * GAP_X
    content_h = 0
    for idx, category in enumerate(categories):
        rows = (len(category["data"]) - 1) // column + 1
        content_h += CAT_HEADER_H + CAT_BOTTOM_GAP + rows * CARD_H + (rows - 1) * GAP_Y
        if idx < len(categories) - 1:
            content_h += SECTION_GAP

    h = HEADER_H + TOP_PADDING + content_h + FOOTER_H
    img = _create_backdrop(w, h)
    _paste_shorekeeper_header(img, w)

    # 顶部守岸人图标 + 光晕
    header_icon = _prepare_header_icon(plugin_icon)
    icon_x, icon_y = PAD_X, (HEADER_H - header_icon.height) // 2
    aura = Image.new("RGBA", (220, 220), (0, 0, 0, 0))
    ImageDraw.Draw(aura).ellipse([36, 36, 184, 184], fill=(56, 189, 248, 85))
    aura = aura.filter(ImageFilter.GaussianBlur(24))
    img.paste(aura, (icon_x - 36, icon_y - 36), aura)
    img.paste(header_icon, (icon_x, icon_y), header_icon)

    draw = ImageDraw.Draw(img)
    text_x = icon_x + header_icon.width + 32
    title_font = core_font(54, weight=700)
    sub_font = core_font(25, weight=420)
    pill_font = core_font(22, weight=580)

    # 主标题与版本胶囊
    draw.text((text_x, 108), title, TEXT_MAIN, font=title_font, anchor="lm")
    title_w = int(math.ceil(title_font.getlength(title)))
    _draw_pill(
        img,
        (text_x + title_w + 18, 90),
        f"v{XiaoAnMenu_version}",
        core_font(23, weight=620),
        fill=(56, 189, 248, 42),
        border=(125, 211, 252, 130),
        text_color=(125, 211, 252),
        pad_x=16,
        height=38,
    )

    # 副标题
    max_sub_w = int(w * 0.56)
    fitted_sub = _fit_text(subtitle, sub_font, max_sub_w)
    draw.text((text_x, 166), fitted_sub, TEXT_BANNER_SUB, font=sub_font, anchor="lm")

    # 统计信息胶囊行
    total_items = sum(len(cat["data"]) for cat in categories)
    p1_w = _draw_pill(
        img,
        (text_x, 204),
        f"共 {len(categories)} 个分类 · {total_items} 项功能",
        pill_font,
        fill=(15, 28, 48, 190),
        border=(148, 163, 184, 70),
        text_color=(226, 232, 240),
        pad_x=16,
        height=38,
        dot_color=(56, 189, 248),
    )
    _draw_pill(
        img,
        (text_x + p1_w + 14, 204),
        "发送对应指令查看插件详情",
        pill_font,
        fill=(15, 28, 48, 160),
        border=(148, 163, 184, 52),
        text_color=(148, 163, 184),
        pad_x=16,
        height=38,
    )

    # 预构建卡片图标遮罩
    squircle_mask, rim_overlay = _build_icon_overlays()
    cat_title_font = core_font(34, weight=680)
    cat_desc_font = core_font(22, weight=420)
    count_font = core_font(21, weight=580)
    card_title_font = core_font(29, weight=660)
    card_title_small_font = core_font(25, weight=660)
    card_desc_font = core_font(20, weight=420)

    y_cursor = HEADER_H + TOP_PADDING
    for cat_idx, category in enumerate(categories):
        cat_key = category.get("key", "")
        accent = CATEGORY_ACCENTS.get(cat_key, DEFAULT_ACCENTS[cat_idx % len(DEFAULT_ACCENTS)])

        # 分类标题左侧竖条与微光
        bar_glow = Image.new("RGBA", (32, 54), (0, 0, 0, 0))
        ImageDraw.Draw(bar_glow).rounded_rectangle([12, 11, 20, 43], radius=4, fill=(*accent, 140))
        bar_glow = bar_glow.filter(ImageFilter.GaussianBlur(7))
        img.paste(bar_glow, (PAD_X - 12, y_cursor), bar_glow)

        bar = Image.new("RGBA", (12, 60), (0, 0, 0, 0))
        ImageDraw.Draw(bar).rounded_rectangle([0, 0, 11, 59], radius=6, fill=(*accent, 255))
        bar_1x = bar.resize((6, 30), Image.Resampling.LANCZOS)
        img.paste(bar_1x, (PAD_X, y_cursor + 12), bar_1x)

        # 分类名称与副标题
        cat_name_x = PAD_X + 20
        draw.text((cat_name_x, y_cursor + 26), category["name"], TEXT_MAIN, font=cat_title_font, anchor="lm")
        cat_name_w = int(math.ceil(cat_title_font.getlength(category["name"])))

        # 右侧数量胶囊（先计算宽度以便截断说明文字与绘制分割线）
        count_text = f"{len(category['data'])} 项"
        count_w = int(math.ceil(count_font.getlength(count_text))) + 32
        count_x = w - PAD_X - count_w
        _draw_pill(
            img,
            (count_x, y_cursor + 9),
            count_text,
            count_font,
            fill=(*accent, 28),
            border=(*accent, 90),
            text_color=accent,
            pad_x=16,
            height=34,
        )

        desc_x = cat_name_x + cat_name_w + 18
        max_desc_w = max(120, count_x - desc_x - 36)
        cat_desc = _fit_text(category["desc"], cat_desc_font, max_desc_w)
        draw.text((desc_x, y_cursor + 28), cat_desc, TEXT_SUB, font=cat_desc_font, anchor="lm")

        # 分类说明与数量胶囊之间的精致细线
        cat_desc_w = int(math.ceil(cat_desc_font.getlength(cat_desc)))
        line_start = desc_x + cat_desc_w + 20
        line_end = count_x - 18
        if line_end - line_start > 24:
            draw.line(
                [(line_start, y_cursor + 27), (line_end, y_cursor + 27)],
                fill=(148, 163, 184, 42),
                width=2,
            )

        y_cursor += CAT_HEADER_H + CAT_BOTTOM_GAP

        # 绘制当前分类的所有卡片
        shadow_tpl, card_tpl = _build_card_template(accent)
        shadow_pad = (shadow_tpl.width - CARD_W) // 2

        for idx, item in enumerate(category["data"]):
            col_i = idx % column
            row_i = idx // column
            cx = PAD_X + col_i * (CARD_W + GAP_X)
            cy = y_cursor + row_i * (CARD_H + GAP_Y)

            img.paste(shadow_tpl, (cx - shadow_pad, cy - shadow_pad), shadow_tpl)
            img.paste(card_tpl, (cx, cy), card_tpl)

            card_icon = _prepare_card_icon(item["icon"], squircle_mask, rim_overlay)
            img.paste(card_icon, (cx + 20, cy + (CARD_H - ICON_BOX) // 2), card_icon)

            tx = cx + 20 + ICON_BOX + 18
            max_tw = CARD_W - (20 + ICON_BOX + 18) - 20

            title_font_use = card_title_font
            if title_font_use.getlength(item["name"]) > max_tw:
                title_font_use = card_title_small_font
            fitted_name = _fit_text(item["name"], title_font_use, max_tw)
            draw.text((tx, cy + 45), fitted_name, TEXT_MAIN, font=title_font_use, anchor="lm")

            fitted_desc = _fit_text(item["desc"], card_desc_font, max_tw)
            draw.text((tx, cy + 86), fitted_desc, TEXT_SUB, font=card_desc_font, anchor="lm")

        rows = (len(category["data"]) - 1) // column + 1
        y_cursor += rows * CARD_H + (rows - 1) * GAP_Y
        if cat_idx < len(categories) - 1:
            y_cursor += SECTION_GAP

    # 页脚
    footer_y = h - FOOTER_H
    draw.line(
        [(PAD_X, footer_y + 18), (w - PAD_X, footer_y + 18)],
        fill=(148, 163, 184, 34),
        width=2,
    )
    footer_text = f"小岸功能菜单 v{XiaoAnMenu_version}  ·  Powered by GsCore"
    draw.text(
        (w // 2, footer_y + 46),
        footer_text,
        TEXT_MUTED,
        font=core_font(20, weight=420),
        anchor="mm",
    )

    return convert_img_sync(img.convert("RGB"))


async def render_menu(
    categories: List[MenuCategory],
    title: str,
    subtitle: str,
    plugin_icon: Image.Image,
    column: int = 4,
) -> bytes:
    return await _render_menu(categories, title, subtitle, plugin_icon, column)
