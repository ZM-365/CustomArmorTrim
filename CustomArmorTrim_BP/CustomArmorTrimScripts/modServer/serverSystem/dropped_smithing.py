# -*- coding: utf-8 -*-
from math import floor

from CustomArmorTrimScripts.modCommon import trim

OUTPUT_TAG = 'custom_trim:smithing_output'


def select_dropped_recipe(armor_slots, transforms, by_name):
    """优先匹配升级，再匹配纹饰；返回 (操作类型, 输入, 成品函数或纹饰组合)，无匹配时返回 None"""
    for (base, addition, template), (build_result, can_transform) in sorted(transforms.items()):
        if base not in by_name or addition not in by_name or template not in by_name:
            continue
        for source in by_name[base]:
            item = source[1]
            if item['count'] == 1 and (can_transform is None or can_transform(item)):
                inputs = source, by_name[template][0], by_name[addition][0]
                return 'upgrade', inputs, build_result
    templates = sorted(trim.TEMPLATES.viewkeys() & by_name.viewkeys())
    additions = sorted(trim.INGREDIENTS.viewkeys() & by_name.viewkeys())
    for base in sorted(armor_slots):
        for source in by_name.get(base, ()):
            for template in templates:
                for addition in additions:
                    inputs = source, by_name[template][0], by_name[addition][0]
                    variant = trim.match_trim(armor_slots, source[1], inputs[2][1], inputs[1][1])
                    if variant:
                        return 'trim', inputs, variant
    return None


class DroppedSmithing(object):
    def __init__(self, system, factory, level_id):
        """初始化掉落物记录、升级配方表、事务回调和事件监听列表"""
        self.system = system
        self.factory = factory
        self.item_comp = system.item_comp
        self.block_info = factory.CreateBlockInfo(level_id)
        self.drops = {}
        self.transforms = {}
        self.transform_items = set()
        self.bootstrapped = False
        self.transact = None
        self.eligible = None
        self.available = None
        self.listeners = (
            ('AddEntityServerEvent', self._add_entity),
            ('EntityRemoveEvent', self._remove_entity),
            ('OnScriptTickServer', self._smithing_tick),
        )

    def register_transform(self, base, addition, template, build_result, can_transform):
        """登记升级配方；底材、材料和模板的物品 ID 必须互异，配方不可重复登记"""
        key = base, addition, template
        if len(set(key)) != len(key):
            raise ValueError('Dropped smithing inputs must use distinct item IDs')
        if key in self.transforms:
            raise ValueError('Duplicate dropped smithing transform')
        self.transforms[key] = build_result, can_transform
        self.transform_items.update(key)

    def configure_transaction(self, transact, eligible, available):
        """设置处理扣料与交付的事务回调，以及掉落物和工位的筛选回调"""
        self.transact, self.eligible, self.available = transact, eligible, available

    def _add_entity(self, args):
        """出现掉落物时记录其实体 ID、维度和物品 ID，稍后再按配方筛选"""
        if args.get('itemName'):
            self.drops[args['id']] = args['dimensionId'], args['itemName']

    def _remove_entity(self, args):
        """实体移除时清理对应的掉落物记录"""
        self.drops.pop(args['id'], None)

    def _bootstrap_drops(self):
        """补录首次锻造检查时已经加载的掉落物"""
        for entity, data in self.system.loaded_actors().iteritems():
            if data['identifier'] == 'minecraft:item':
                item = self.item_comp.GetDroppedItem(entity, True)
                if item:
                    self.drops[entity] = data['dimensionId'], item['newItemName']
        self.bootstrapped = True

    def _smithing_tick(self, args=None):
        """按维度和方块坐标归集候选掉落物，并检查所在锻造台能否处理配方"""
        if not self.bootstrapped:
            self._bootstrap_drops()
        stations = {}
        for entity, (dimension, name) in self.drops.items():
            if (name not in trim.TEMPLATES and name not in trim.INGREDIENTS
                    and name not in self.system.armor_slots and name not in self.transform_items):
                continue
            pos = self.factory.CreatePos(entity).GetPos()
            if pos is None:
                continue
            x, y, z = pos
            block = (int(floor(x)), int(floor(y - 0.85)), int(floor(z)))
            if y - block[1] <= 1.6:
                stations.setdefault((dimension, block), []).append((entity, name, pos))
        for (dimension, block), entries in sorted(stations.items()):
            if len(entries) < 3 or (self.available is not None and not self.available(dimension, block)):
                continue
            block_info = self.block_info.GetBlockNew(block, dimension)
            if block_info and block_info['name'] == 'minecraft:smithing_table':
                self._forge(dimension, block, entries)

    def _forge(self, dimension, block, entries):
        """筛选锻造台上的输入、匹配一组配方，并交给默认交换流程或自定义事务处理"""
        by_name = {}
        for entity, name, pos in sorted(entries):
            if self.eligible is not None and not self.eligible(entity):
                continue
            if self.factory.CreateTag(entity).EntityHasTag(OUTPUT_TAG):
                continue
            item = self.item_comp.GetDroppedItem(entity, True)
            if item and item.get('newItemName') == name and item.get('count', 0) > 0:
                by_name.setdefault(name, []).append((entity, item, pos))
        operation = select_dropped_recipe(self.system.armor_slots, self.transforms, by_name)
        if operation is not None:
            kind, inputs, payload = operation
            base = inputs[0][1]
            result = payload(base) if kind == 'upgrade' else self.system.apply_trim(base, *payload)
            result['count'] = 1
            if self.transact is None:
                self._exchange(dimension, block, inputs, result)
            else:
                self.transact(dimension, block, inputs, result, kind)

    def _exchange(self, dimension, block, inputs, result):
        """各消耗一件输入，生成并标记成品掉落物，再返还堆叠中的余料"""
        consumed = []
        # 销毁输入后再生成余料，防止余料被原输入堆叠合并
        for entity_id, item, pos in inputs:
            if not self.system.DestroyEntity(entity_id):
                self._restore_inputs(dimension, consumed)
                raise RuntimeError('Could not consume smithing input ' + entity_id)
            self.drops.pop(entity_id, None)
            consumed.append((item, pos))

        x, y, z = block
        output = self.system.CreateEngineItemEntity(self._drop_payload(result), dimension,
                                                    (x + 0.5, y + 1.1, z + 0.5))
        if output in (None, '-1', -1):
            self._restore_inputs(dimension, consumed)
            raise RuntimeError('Could not create the forged armor')
        self.drops.pop(output, None)
        marked = self.factory.CreateTag(output).AddEntityTag(OUTPUT_TAG)

        remainders = []
        for item, pos in consumed:
            if item['count'] > 1:
                remainder = item.copy()
                remainder['count'] -= 1
                remainders.append((remainder, pos))
        self._restore_inputs(dimension, remainders)
        if not marked:
            raise RuntimeError('Could not mark the forged armor ' + output)

    def _restore_inputs(self, dimension, items):
        """在物品原来的位置生成要返还的掉落物，用于退回余料或恢复已扣除的输入"""
        failed = []
        for item, pos in items:
            if not self.system.CreateEngineItemEntity(self._drop_payload(item), dimension, pos):
                failed.append(item['newItemName'])
        if failed:
            raise RuntimeError('Could not return smithing drops: %s' % ', '.join(failed))

    @staticmethod
    def _drop_payload(item):
        """复制物品数据"""
        payload = item.copy()
        if 'Damage' in trim.nbt_value(payload.get('userData') or {}):
            payload.pop('durability', None)
        return payload
