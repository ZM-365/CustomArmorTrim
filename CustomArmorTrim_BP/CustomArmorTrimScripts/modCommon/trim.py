# -*- coding: utf-8 -*-
# 请勿调整图案或材料的顺序，否则需重新生成贴图
PATTERNS = (
    ('sentry', '哨兵'), ('vex', '恼鬼'), ('wild', '荒野'),
    ('coast', '海岸'), ('dune', '沙丘'), ('wayfinder', '向导'),
    ('raiser', '牧民'), ('shaper', '塑造'), ('host', '雇主'),
    ('ward', '监守'), ('silence', '幽静'), ('tide', '潮汐'),
    ('snout', '猪鼻'), ('rib', '肋骨'), ('eye', '眼眸'),
    ('spire', '尖塔'), ('bolt', '镶铆'), ('flow', '涡流'),
)
MATERIALS = (
    ('quartz', 'quartz', '石英', '§h'),
    ('iron', 'iron_ingot', '铁', '§i'),
    ('netherite', 'netherite_ingot', '下界合金', '§j'),
    ('redstone', 'redstone', '红石', '§m'),
    ('copper', 'copper_ingot', '铜', '§n'),
    ('gold', 'gold_ingot', '金', '§p'),
    ('emerald', 'emerald', '绿宝石', '§q'),
    ('diamond', 'diamond', '钻石', '§s'),
    ('lapis', 'lapis_lazuli', '青金石', '§t'),
    ('amethyst', 'amethyst_shard', '紫水晶', '§u'),
    ('resin', 'resin_brick', '树脂', '§v'),
)

SLOTS = ('head', 'chest', 'legs', 'feet')
KINDS = ('helmet', 'chestplate', 'leggings', 'boots')
QUERIES = tuple('query.mod.customarmortrim_' + slot for slot in SLOTS)
TRIM_ATTR = 'customarmortrim_entity_armor'
EMPTY_TRIMS = (0,) * len(SLOTS)
ARMOR = dict(('custom_trim:black_' + kind, slot) for kind, slot in zip(KINDS, SLOTS))

PATTERN_NAMES = dict(PATTERNS)
MATERIAL_NAMES = dict((key, (name, color)) for key, _, name, color in MATERIALS)
TRIM_VARIANTS = tuple((pattern, material) for pattern, _ in PATTERNS
                      for material, _, _, _ in MATERIALS)
TRIM_INDICES = dict((variant, index) for index, variant in enumerate(TRIM_VARIANTS, 1))


TEMPLATES = dict(('minecraft:' + pattern + '_armor_trim_smithing_template', pattern)
                 for pattern, _ in PATTERNS)
INGREDIENTS = dict(('minecraft:' + item, material) for material, item, _, _ in MATERIALS)
LEGACY_HANDLERS = {}


def register_legacy_armor(item_id, reader, cleaner):
    """登记指定物品的旧纹饰读取和清理函数；重复登记会覆盖"""
    LEGACY_HANDLERS[item_id] = reader, cleaner


def nbt_value(value):
    """取出带类型标记的 NBT 值；未包装的数据原样返回"""
    if isinstance(value, dict) and '__type__' in value and '__value__' in value:
        return value['__value__']
    return value


def native_variant(item):
    """读取原版 Trim NBT，返回已知的 (图案, 材料)；缺失或无效时返回 None"""
    data = nbt_value(item.get('userData') or {})
    tag = nbt_value(data.get('Trim'))
    if not isinstance(tag, dict):
        return None
    pattern, material = (nbt_value(tag.get(key)) for key in ('Pattern', 'Material'))
    if not isinstance(pattern, basestring) or not isinstance(material, basestring):
        return None
    variant = tuple(value.split(':', 1)[-1] if value.startswith('minecraft:') else value
                    for value in (pattern, material))
    return variant if variant in TRIM_INDICES else None


def item_trim_variant(item):
    """优先读取原版纹饰；未读到有效组合时尝试该物品已登记的旧格式读取函数"""
    if not item:
        return None
    variant = native_variant(item)
    legacy = LEGACY_HANDLERS.get(item.get('newItemName') or item.get('itemName'))
    return legacy[0](item) if variant is None and legacy is not None else variant


def item_trim_index(item):
    """按物品的纹饰组合返回贴图编号；无可用纹饰时返回 0"""
    return TRIM_INDICES.get(item_trim_variant(item), 0)


def match_trim(armor_slots, base, addition, template):
    """匹配单件已登记盔甲的模板与材料；无效组合或与现有纹饰相同时返回 None"""
    if base.get('newItemName') not in armor_slots or base.get('count') != 1:
        return None
    variant = TEMPLATES.get(template.get('newItemName')), INGREDIENTS.get(addition.get('newItemName'))
    return variant if variant in TRIM_INDICES and variant != item_trim_variant(base) else None


def icon_layer(kind, material):
    """根据盔甲部位和材料，返回 item_texture.json 中对应的背包图标叠加层名称"""
    return 'custom_trim_icon_%s_%s' % (kind, material)


def tooltip_block(pattern, material):
    """生成物品说明里的纹饰段落"""
    name, color = MATERIAL_NAMES[material]
    return ('\n§7升级：\n %s%s盔甲纹饰\n %s%s质§r' %
            (color, PATTERN_NAMES[pattern], color, name))


def trimmed_tips(tips, old_index, pattern, material):
    """移除旧的纹饰说明，把新说明放在附魔说明前"""
    if old_index:
        previous = tooltip_block(*TRIM_VARIANTS[old_index - 1])
        tips = tips.replace(previous, '', 1)
    before, token, after = tips.partition('%enchanting%')
    return before + tooltip_block(pattern, material) + token + after
