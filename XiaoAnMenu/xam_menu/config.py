"""小岸功能菜单的配置项。"""

from typing import Dict

from gsuid_core.data_store import get_res_path
from gsuid_core.utils.plugins_config.models import GSC, GsIntConfig, GsStrConfig, GsListStrConfig
from gsuid_core.utils.plugins_config.gs_config import StringConfig

CONFIG_PATH = get_res_path("XiaoAnMenu") / "config.json"

CONFIG_DEFAULT: Dict[str, GSC] = {
    "ExcludePlugins": GsListStrConfig(
        title="排除插件",
        desc="填插件目录名或帮助注册名，命中后不再出现在小岸功能菜单里，每行一个。",
        data=[],
    ),
    "MenuColumn": GsIntConfig(
        title="每行卡片数",
        desc="菜单卡片的列数，默认 4；列数越多图越宽，建议 3~4。",
        data=4,
        max_value=6,
    ),
    "BannerSubText": GsStrConfig(
        title="菜单副标题",
        desc="显示在「小岸功能菜单」标题下方的一行小字。",
        data="全部插件帮助入口 · 帮助命令 + 功能说明",
    ),
}

XiaoAnMenuConfig = StringConfig("XiaoAnMenu", CONFIG_PATH, CONFIG_DEFAULT)
