"""收集各插件注册的帮助入口，整理成小岸功能菜单的数据。"""

from __future__ import annotations

import json
from typing import List, Iterator, TypedDict
from pathlib import Path
from dataclasses import dataclass

from PIL import Image

from gsuid_core.sv import SL, get_plugin_available_prefix
from gsuid_core.help.utils import ICON as DEFAULT_ICON, plugins_help

DATA_PATH = Path(__file__).parent / "menus.json"
TEX_DIR = Path(__file__).parent / "texture2d"
PLUGINS_ROOT = Path(__file__).resolve().parents[3]
SELF_NAMES = {"XiaoAnMenu", "小岸功能菜单"}

_SEND_PREFIX = "发送 "
_HELP_SUFFIX = " 获得帮助"


class MenuItem(TypedDict):
    name: str
    desc: str
    icon: Image.Image


class MenuCategory(TypedDict):
    key: str
    name: str
    desc: str
    data: List[MenuItem]


@dataclass(frozen=True, slots=True)
class CategoryDef:
    key: str
    name: str
    desc: str


@dataclass(frozen=True, slots=True)
class PluginSpec:
    plugin: str
    category: str
    desc: str
    name: str = ""
    suffix: str = ""
    icon: str = ""
    order: int = 9999


@dataclass(frozen=True, slots=True)
class ManualSpec:
    plugin: str
    category: str
    desc: str
    suffix: str = "帮助"
    command: str = ""
    icon: str = ""


def _load_data() -> tuple[List[CategoryDef], dict[str, PluginSpec], List[ManualSpec]]:
    with DATA_PATH.open(encoding="utf-8") as fp:
        raw = json.load(fp)
    categories = [CategoryDef(**item) for item in raw["categories"]]
    specs = {
        name: PluginSpec(**value, order=idx)
        for idx, (name, value) in enumerate(raw["plugins"].items())
    }
    manual = [ManualSpec(**item) for item in raw["manual"]]
    return categories, specs, manual


CATEGORY_DEFS, PLUGIN_SPECS, MANUAL_SPECS = _load_data()
PLUGIN_ORDER_BY_NAME: dict[str, int] = {
    spec.plugin.lower(): spec.order for spec in PLUGIN_SPECS.values()
}


def _extract_command(eg: str) -> str:
    """从 register_help 的示例里取出真正的帮助命令。"""
    if eg.startswith(_SEND_PREFIX) and eg.endswith(_HELP_SUFFIX):
        return eg[len(_SEND_PREFIX) : -len(_HELP_SUFFIX)].strip()
    return eg.strip()


def _is_excluded(names: set[str], excluded: List[str]) -> bool:
    return any(item in names for item in (name.strip().lower() for name in excluded) if item)


def _load_custom_icon(icon_rel: str) -> Image.Image | None:
    if not icon_rel:
        return None
    icon_path = (TEX_DIR / icon_rel).resolve()
    if TEX_DIR.resolve() not in icon_path.parents and icon_path != TEX_DIR.resolve():
        return None
    if icon_path.is_file():
        with Image.open(icon_path) as icon:
            return icon.convert("RGBA")
    return None


def _load_icon(plugin: str, custom_icon: str = "") -> Image.Image:
    custom = _load_custom_icon(custom_icon)
    if custom is not None:
        return custom
    icon_path = PLUGINS_ROOT / plugin / "ICON.png"
    if icon_path.is_file():
        with Image.open(icon_path) as icon:
            return icon.convert("RGBA")
    with Image.open(DEFAULT_ICON) as icon:
        return icon.convert("RGBA")


def _registered_entries() -> Iterator[tuple[str, str, Image.Image]]:
    category = plugins_help.get("插件帮助一览")
    if category is None:
        return
    for item in category["data"]:
        yield item["name"], item["eg"], item["icon"]


def _spec_command(spec: PluginSpec, eg: str) -> str:
    if spec.suffix:
        prefix = get_plugin_available_prefix(spec.plugin) if spec.plugin in SL.plugins else ""
        return f"{prefix}{spec.suffix}"
    if spec.name:
        return spec.name
    return _extract_command(eg)


def build_menu(excluded: List[str]) -> List[MenuCategory]:
    """把已注册帮助和手工补充项合并成按分类排好的菜单。"""
    buckets: dict[str, List[tuple[int, int, MenuItem]]] = {category.key: [] for category in CATEGORY_DEFS}
    seen_plugins: set[str] = set()
    seen_commands: set[str] = set()
    seq = 0

    for registry_name, eg, icon in _registered_entries():
        spec = PLUGIN_SPECS.get(registry_name)
        plugin = spec.plugin if spec is not None else registry_name
        names = {registry_name.lower(), plugin.lower()}
        if registry_name in SELF_NAMES or _is_excluded(names, excluded):
            continue
        command = _spec_command(spec, eg) if spec is not None else _extract_command(eg)
        desc = spec.desc if spec is not None else f"{registry_name} 插件帮助"
        category_key = spec.category if spec is not None else "other"
        resolved_icon = _load_custom_icon(spec.icon) if spec is not None and spec.icon else None
        final_icon = resolved_icon if resolved_icon is not None else icon
        order = spec.order if spec is not None else 10000
        buckets.setdefault(category_key, []).append(
            (order, seq, MenuItem(name=command, desc=desc, icon=final_icon))
        )
        seq += 1
        seen_plugins.add(plugin.lower())
        seen_commands.add(command)

    for manual in MANUAL_SPECS:
        if manual.plugin not in SL.plugins or _is_excluded({manual.plugin.lower()}, excluded):
            continue
        if manual.plugin.lower() in seen_plugins:
            continue
        command = manual.command or f"{get_plugin_available_prefix(manual.plugin)}{manual.suffix}"
        if command in seen_commands:
            continue
        order = PLUGIN_ORDER_BY_NAME.get(manual.plugin.lower(), 10000)
        buckets.setdefault(manual.category, []).append(
            (order, seq, MenuItem(name=command, desc=manual.desc, icon=_load_icon(manual.plugin, manual.icon)))
        )
        seq += 1
        seen_commands.add(command)

    result: List[MenuCategory] = []
    for category in CATEGORY_DEFS:
        entries = buckets.get(category.key, [])
        if not entries:
            continue
        entries.sort(key=lambda item: (item[0], item[1]))
        result.append(
            MenuCategory(
                key=category.key,
                name=category.name,
                desc=category.desc,
                data=[item[2] for item in entries],
            )
        )
    return result
