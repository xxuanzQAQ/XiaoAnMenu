"""小岸功能菜单：把各插件注册的帮助入口汇总成一张总菜单。"""

from pathlib import Path

from PIL import Image

from gsuid_core.sv import SV
from gsuid_core.bot import Bot
from gsuid_core.models import Event
from gsuid_core.help.utils import register_help

from .config import XiaoAnMenuConfig
from .render import render_menu
from .registry import build_menu

ICON_PATH = Path(__file__).resolve().parents[2] / "ICON.png"
with Image.open(ICON_PATH) as _icon:
    ICON = _icon.convert("RGBA")

sv_menu = SV("小岸功能菜单", priority=0)


@sv_menu.on_fullmatch(
    ("帮助",),
    block=True,
    to_ai="""返回「小岸功能菜单」：把已安装插件注册的帮助入口按游戏/功能分类汇总成一张图。

当用户问「帮助 / 菜单 / 有哪些插件 / 怎么用」时调用。
Args:
    text: 无需参数，留空即可。
""",
)
async def send_menu(bot: Bot, ev: Event):
    excluded = XiaoAnMenuConfig.get_config("ExcludePlugins").data
    column = XiaoAnMenuConfig.get_config("MenuColumn").data
    subtitle = XiaoAnMenuConfig.get_config("BannerSubText").data
    categories = build_menu(excluded)
    await bot.send(await render_menu(categories, "小岸功能菜单", subtitle, ICON, column))


register_help("小岸功能菜单", "帮助", ICON.copy())
