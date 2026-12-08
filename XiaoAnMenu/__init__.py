"""init"""

from gsuid_core.sv import Plugins

# 接管裸命令「帮助」：不设前缀，用户直接发「帮助」即打开小岸功能菜单。
# 需要恢复 GsCore 自带帮助时，在控制台禁用本插件即可。
Plugins(
    name="XiaoAnMenu",
    force_prefix=[],
    allow_empty_prefix=True,
    alias=["小岸功能菜单", "小岸帮助", "功能菜单"],
)
