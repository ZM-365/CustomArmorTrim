# -*- coding: utf-8 -*-
import argparse
from copy import deepcopy
import json
from pathlib import Path
from runpy import run_path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent
BP = ROOT / 'CustomArmorTrim_BP'
RP = ROOT / 'CustomArmorTrim_RP'
TRIM = run_path(str(BP / 'CustomArmorTrimScripts/modCommon/trim.py'))
MODEL_PATH = 'textures/entity/custom_trim'
ICON_PATH = 'textures/items/custom_trim'
LIFT = 0.01
PIECES = (
    ('head', 'head', 'helmet', 'humanoid', 165, 2, ('head', 'hat'), 'helmet'),
    ('chest', 'torso', 'chestplate', 'humanoid', 240, 6, ('body', 'rightArm', 'leftArm'), 'chest'),
    ('legs', 'legs', 'leggings', 'humanoid_leggings', 225, 5, ('body', 'rightLeg', 'leftLeg'), 'leg'),
    ('feet', 'feet', 'boots', 'humanoid', 195, 2, ('rightLeg', 'leftLeg'), 'boot'),
)
ARMOR_MATERIALS = [{'*': 'variable.is_enchanted ? Material.enchanted : Material.default'}]


def write_json(path, data):
    """创建父目录，并以 UTF-8 写入可直接编辑的 JSON。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def read_image(path):
    """读取原版贴图并转换为统一的 RGBA 格式。"""
    with Image.open(path) as image:
        return image.convert('RGBA')


def save_texture(path, image):
    """按给定的相对路径把 PNG 保存到资源包。"""
    target = RP / (path + '.png')
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target)


def black_image(alpha):
    """生成纯黑贴图，沿用传入的透明度来保留原图轮廓。"""
    image = Image.new('RGBA', alpha.size)
    image.putalpha(alpha)
    return image


def recolor(image, palette):
    """按材料调色板替换纹饰颜色，保留图案的透明区域。"""
    recolored = Image.new('RGBA', image.size)
    recolored.putdata([
        (*palette[pixel[:3]], pixel[3]) if pixel[3] else (0, 0, 0, 0)
        for pixel in image.get_flattened_data()
    ])
    return recolored


def generate_textures(vanilla):
    """从原版贴图生成纯黑盔甲本体、穿戴纹饰、背包图标和图标贴图表。"""
    trims = vanilla / 'textures/trims'
    colors = trims / 'color_palettes'
    source = [pixel[:3] for pixel in read_image(colors / 'trim_palette.png').get_flattened_data()]
    palettes = {
        material: dict(zip(source, (pixel[:3] for pixel in
                                  read_image(colors / (material + '.png')).get_flattened_data())))
        for material, _, _, _ in TRIM['MATERIALS']
    }
    for layout, armor_num, suffix in (('humanoid', 1, ''), ('humanoid_leggings', 2, '_leggings')):
        masks = {pattern: read_image(trims / (pattern + suffix + '.png'))
                 for pattern, _ in TRIM['PATTERNS']}
        alpha = read_image(vanilla / ('textures/models/armor/iron_%d.png' % armor_num)).getchannel('A')
        for mask in masks.values():
            alpha = ImageChops.lighter(alpha, mask.getchannel('A'))
        save_texture('%s/%s' % (MODEL_PATH, layout), black_image(alpha))
        for index, (pattern, material) in enumerate(TRIM['TRIM_VARIANTS'], 1):
            save_texture('%s/trim/%s/%d' % (MODEL_PATH, layout, index),
                         recolor(masks[pattern], palettes[material]))

    atlas = {}
    for kind in TRIM['KINDS']:
        icon = 'black_' + kind
        path = ICON_PATH + '/' + icon
        alpha = read_image(vanilla / ('textures/items/iron_%s.png' % kind)).getchannel('A')
        save_texture(path, black_image(alpha))
        atlas['custom_trim_' + icon] = {'textures': path}
        mask = read_image(trims / ('items/%s_trim.png' % kind))
        mask.putalpha(ImageChops.multiply(mask.getchannel('A'), alpha))
        for material, palette in palettes.items():
            overlay = '%s/trim/%s_%s' % (ICON_PATH, kind, material)
            save_texture(overlay, recolor(mask, palette))
            atlas[TRIM['icon_layer'](kind, material)] = {'textures': overlay}
    write_json(RP / 'textures/item_texture.json', {
        'resource_pack_name': 'CustomArmorTrim', 'texture_name': 'atlas.items', 'texture_data': atlas,
    })


def generate_piece(vanilla_models, piece, controllers):
    """生成一件盔甲的物品定义、本体模型和纹饰模型，并登记它的渲染控制器。"""
    slot, enchant_slot, kind, layout, durability, protection, bone_names, skin_layer = piece
    name = 'black_' + kind
    identifier = 'custom_trim:' + name
    write_json(BP / ('items/%s.json' % name), {
        'format_version': '1.21.130',
        'minecraft:item': {
            'description': {'identifier': identifier, 'menu_category': {'category': 'equipment'}},
            'components': {
                'minecraft:icon': {'textures': {'default': 'custom_trim_' + name}},
                'minecraft:max_stack_size': 1,
                'minecraft:wearable': {'slot': 'slot.armor.' + slot, 'protection': protection},
                'minecraft:durability': {'max_durability': durability},
                'minecraft:enchantable': {'slot': 'armor_' + enchant_slot, 'value': 9},
            },
        },
    })

    base = deepcopy(vanilla_models['geometry.player.armor.base'])
    inner = kind == 'leggings'
    for bone in base['bones']:
        if bone['name'] not in bone_names:
            bone.pop('cubes', None)
            continue
        bone.pop('neverRender', None)
        inflate = {'body': 1.01, 'hat': 1.5}.get(bone['name'], 1.0)
        if inner:
            inflate = 0.49 if bone['name'].endswith('Leg') else 0.5
        for cube in bone['cubes']:
            cube['inflate'] = inflate
    entity_base = deepcopy(base)
    for bone in entity_base['bones']:
        if bone['name'] != 'rightItem':
            bone.pop('parent', None)
    geometry = 'geometry.custom_trim.' + name
    models = {'format_version': vanilla_models['format_version']}
    for model_name, model in ((geometry, base), (geometry + '_entity', entity_base)):
        outer = deepcopy(model)
        for bone in outer['bones']:
            for cube in bone.get('cubes', ()):
                cube['inflate'] = round(cube['inflate'] + LIFT, 4)
        models[model_name] = model
        models[model_name + '_trim'] = outer
    write_json(RP / ('models/entity/%s.geo.json' % name), models)
    variant_count = len(TRIM['TRIM_VARIANTS'])
    textures = {'default': '%s/%s' % (MODEL_PATH, layout),
                'enchanted': 'textures/misc/enchanted_actor_glint'}
    for index in range(1, variant_count + 1):
        textures['trim_%d' % index] = '%s/trim/%s/%d' % (MODEL_PATH, layout, index)
    variable = 'variable.customarmortrim_' + slot
    worn = "context.item_slot != 'main_hand' && context.item_slot != 'off_hand'"
    trim_controller = 'controller.render.customarmortrim.' + slot
    attachable = {
        'identifier': identifier,
        'materials': {'default': 'armor', 'enchanted': 'armor_enchanted'},
        'geometry': {'default': geometry + '_entity', 'trim': geometry + '_entity_trim'},
        'textures': textures,
        'scripts': {
            'parent_setup': 'variable.%s_layer_visible = 0.0;' % skin_layer,
            'pre_animation': ['%s = (%s) ? query.mod.customarmortrim_%s : 0.0;' % (variable, worn, slot)],
        },
        'render_controllers': [{'controller.render.customarmortrim.base': worn},
                               {trim_controller: variable + ' > 0.0'}],
    }
    player_attachable = deepcopy(attachable)
    player_attachable['identifier'] = identifier + '.player'
    player_attachable['item'] = {identifier: "query.owner_identifier == 'minecraft:player'"}
    player_attachable['geometry'] = {'default': geometry, 'trim': geometry + '_trim'}
    player_attachable['animations'] = {'offset': 'animation.armor.%s.offset' % kind}
    player_attachable['scripts']['animate'] = ['offset']
    for suffix, description in (('', attachable), ('.player', player_attachable)):
        write_json(RP / ('attachables/%s%s.json' % (name, suffix)), {
            'format_version': '1.10.0',
            'minecraft:attachable': {'description': description},
        })
    controllers[trim_controller] = {
        'geometry': 'Geometry.trim',
        'materials': ARMOR_MATERIALS,
        'arrays': {'textures': {'Array.wearable_trim': ['Texture.trim_1'] + [
            'Texture.trim_%d' % index for index in range(1, variant_count + 1)
        ]}},
        'textures': ['Array.wearable_trim[%s]' % variable, 'Texture.enchanted'],
    }


def main():
    """从命令行读取原版资源包目录，生成四件盔甲的全部资源和中英文名称。"""
    parser = argparse.ArgumentParser(description='生成 CustomArmorTrim 用于打包的盔甲与纹饰资源')
    parser.add_argument('vanilla', type=Path, help='原版资源包目录')
    args = parser.parse_args()
    vanilla_models = json.loads((args.vanilla / 'models/entity/player_armor.json').read_text(encoding='utf-8'))
    generate_textures(args.vanilla)
    controllers = {'controller.render.customarmortrim.base': {
        'geometry': 'Geometry.default', 'materials': ARMOR_MATERIALS,
        'textures': ['Texture.default', 'Texture.enchanted'],
    }}
    for piece in PIECES:
        generate_piece(vanilla_models, piece, controllers)
    write_json(RP / 'render_controllers/custom_trim.json', {
        'format_version': '1.8.0', 'render_controllers': controllers,
    })
    text_path = RP / 'texts'
    write_json(text_path / 'languages.json', ['en_US', 'zh_CN'])
    for locale, names in (('en_US', ('Black Helmet', 'Black Chestplate', 'Black Leggings', 'Black Boots')),
                          ('zh_CN', ('纯黑头盔', '纯黑胸甲', '纯黑护腿', '纯黑靴子'))):
        (text_path / (locale + '.lang')).write_text(''.join(
            'item.custom_trim:black_%s.name=%s\n' % (kind, name)
            for kind, name in zip(TRIM['KINDS'], names)
        ), encoding='utf-8')


if __name__ == '__main__':
    main()
