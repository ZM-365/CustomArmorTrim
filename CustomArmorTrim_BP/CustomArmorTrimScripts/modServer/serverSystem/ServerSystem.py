# -*- coding: utf-8 -*-
from copy import deepcopy

import mod.server.extraServerApi as serverApi
from CustomArmorTrimScripts.modCommon import modConfig, trim
from CustomArmorTrimScripts.modServer.serverSystem.dropped_smithing import DroppedSmithing

ServerSystem = serverApi.GetServerSystemCls()


class CustomArmorTrimServerSystem(ServerSystem):
    def __init__(self, namespace, system_name):
        """初始化盔甲登记和实体纹饰同步，并按配置启用掉落锻造"""
        ServerSystem.__init__(self, namespace, system_name)
        self.factory = serverApi.GetEngineCompFactory()
        level_id = serverApi.GetLevelId()
        self.item_comp = self.factory.CreateItem(level_id)
        self.armor_slots = trim.ARMOR.copy() if modConfig.EnableExampleArmor else {}
        self.icon_prefixes = {}
        enums = serverApi.GetMinecraftEnum()
        self.armor_pos = enums.ItemPosType.ARMOR
        self.armor_order = (enums.ArmorSlotType.HEAD, enums.ArmorSlotType.BODY,
                            enums.ArmorSlotType.LEG, enums.ArmorSlotType.FOOT)
        self.entity_equipment = {}
        self.ListenForEvent(serverApi.GetEngineNamespace(), serverApi.GetEngineSystemName(),
                            'OnScriptTickServer', self, self._sync_entity_trims)
        self.smithing = None
        if modConfig.EnableDroppedSmithing:
            self.smithing = DroppedSmithing(self, self.factory, level_id)
            for event, handler in self.smithing.listeners:
                self.ListenForEvent(serverApi.GetEngineNamespace(), serverApi.GetEngineSystemName(),
                                    event, self.smithing, handler)

    def register_transform(self, base, addition, template, build_result, can_transform=None):
        """为已启用的掉落锻造登记升级配方及可选的底材筛选函数"""
        self.smithing.register_transform(base, addition, template, build_result, can_transform)


    def configure_drop_transaction(self, transact, eligible, available):
        """为已启用的掉落锻造设置自定义事务、掉落物筛选和工位可用性回调"""
        self.smithing.configure_transaction(transact, eligible, available)


    @staticmethod
    def loaded_actors():
        """返回服务端引擎当前已加载的非玩家实体信息"""
        return serverApi.GetEngineActor()

    def _sync_entity_trims(self, args=None):
        """读取所有已加载的非玩家实体护甲槽，纹饰编号变化时才同步"""
        loaded_entities = self.loaded_actors()
        for entity_id in self.entity_equipment.viewkeys() - loaded_entities.viewkeys():
            del self.entity_equipment[entity_id]
        for entity_id in loaded_entities.viewkeys() - self.entity_equipment.viewkeys():
            if loaded_entities[entity_id]['identifier'] == 'minecraft:item':
                continue
            self.entity_equipment[entity_id] = (
                self.factory.CreateItem(entity_id), self.factory.CreateModAttr(entity_id),
            )

        for items, attrs in self.entity_equipment.itervalues():
            indices = tuple(trim.item_trim_index(items.GetEntityItem(self.armor_pos, slot, True))
                            for slot in self.armor_order)
            if indices != attrs.GetAttr(trim.TRIM_ATTR, trim.EMPTY_TRIMS):
                attrs.SetAttr(trim.TRIM_ATTR, indices)

    def apply_trim(self, armor_item, pattern, material):
        """返回写入 Trim NBT、物品说明和图标叠加层后的盔甲副本"""
        slot = self.armor_slots.get(armor_item.get('newItemName')) if isinstance(armor_item, dict) else None
        if slot is None:
            raise ValueError('Expected a registered armor item')
        if pattern not in trim.PATTERN_NAMES or material not in trim.MATERIAL_NAMES:
            raise ValueError('Unknown armor trim pattern or material: %r, %r' % (pattern, material))

        result = deepcopy(armor_item)
        legacy = trim.LEGACY_HANDLERS.get(result['newItemName'])
        if legacy is not None:
            legacy[1](result)
        old_index = trim.TRIM_INDICES.get(trim.native_variant(result), 0)
        if result.get('userData') is None:
            result['userData'] = {}
        user_data = trim.nbt_value(result['userData'])
        user_data['Trim'] = {
            'Pattern': {'__type__': 8, '__value__': str(pattern)},
            'Material': {'__type__': 8, '__value__': str(material)},
        }
        tips = result.get('customTips') or '%name%%category%%enchanting%'
        if isinstance(tips, unicode):
            tips = tips.encode('utf-8')
        result['customTips'] = trim.trimmed_tips(tips, old_index, pattern, material)
        kind = trim.KINDS[trim.SLOTS.index(slot)]
        prefix = self.icon_prefixes.get(result['newItemName'])
        icon = prefix + material if prefix is not None else trim.icon_layer(kind, material)
        if self.item_comp.GetItemLayer(result, 1) != icon and not self.item_comp.SetItemLayer(result, 1, icon):
            raise RuntimeError('Could not apply the armor trim icon layer')
        return result

    def register_armor(self, item_id, slot, icon_prefix=None):
        """登记一种可加纹饰的盔甲及其穿戴部位，重复登记时返回 False"""
        if not isinstance(item_id, basestring) or ':' not in item_id or slot not in trim.SLOTS:
            raise ValueError('Expected a namespaced item ID and an armor slot')
        if item_id in self.armor_slots:
            return False
        self.armor_slots[item_id] = slot
        if icon_prefix is not None:
            self.icon_prefixes[item_id] = icon_prefix
        return True

    def Destroy(self):
        """卸载服务端系统时，取消护甲同步和掉落锻造的事件监听"""
        self.UnListenForEvent(serverApi.GetEngineNamespace(), serverApi.GetEngineSystemName(),
                              'OnScriptTickServer', self, self._sync_entity_trims)
        if self.smithing is not None:
            for event, handler in self.smithing.listeners:
                self.UnListenForEvent(serverApi.GetEngineNamespace(), serverApi.GetEngineSystemName(),
                                      event, self.smithing, handler)
