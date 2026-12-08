# 小岸功能菜单（XiaoAnMenu）

把各插件注册到 GsCore 的帮助入口汇总成一张按游戏 / 功能分类的总菜单。

- 发「帮助」即可打开（接管核心自带的裸「帮助」）。
- 菜单条目来自各插件调用 `register_help()` 注册的帮助命令，新装插件自动收录。
- 少数有帮助命令但没注册的插件，在 `XiaoAnMenu/xam_menu/menus.json` 的 `manual` 里补充。
- 排版复用 GsCore 帮助图的暗色模板，视觉风格与 XutheringWavesUID / PGRUID 帮助一致。

## 配置

网页控制台 → 插件配置 → XiaoAnMenu：

| 配置项 | 说明 |
| --- | --- |
| 排除插件 | 填插件目录名或帮助注册名，命中后不收录 |
| 每行卡片数 | 默认 4，建议 3~4 |
| 菜单副标题 | 标题下方那行小字 |

## 菜单数据

`XiaoAnMenu/xam_menu/menus.json`：

- `categories`：分类顺序、名称、副标题。
- `plugins`：以 `register_help` 的注册名作 key，配置分类、显示命令、功能说明。
- `manual`：未注册帮助的插件补充项；`suffix` 会与插件当前前缀拼接，也可用 `command` 写死。

新插件没写进 `plugins` 时，会自动落到「其他功能」，用注册的示例命令作条目名。
