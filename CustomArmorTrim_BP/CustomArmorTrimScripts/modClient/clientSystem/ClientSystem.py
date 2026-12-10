# -*- coding: utf-8 -*-
import mod.client.extraClientApi as clientApi
from CustomArmorTrimScripts.modCommon.trim import EMPTY_TRIMS, QUERIES, TRIM_ATTR, item_trim_index

ClientSystem = clientApi.GetClientSystemCls()
EMPTY_ARMOR = (None,) * len(QUERIES)


class CustomArmorTrimClientSystem(ClientSystem):
    def __init__(self, namespace, system_name):
        """注册 Molang 查询变量和客户端事件，登记当前已加载的穿戴者"""
        ClientSystem.__init__(self, namespace, system_name)
        self.factory = clientApi.GetEngineCompFactory()
        self.armor_pos = clientApi.GetMinecraftEnum().ItemPosType.ARMOR
        self.players = {}
        self.entities = {}
        self.game = self.factory.CreateGame(clientApi.GetLevelId())
        self.query_registry = self.factory.CreateQueryVariable(clientApi.GetLevelId())
        for query in QUERIES:
            if not self.query_registry.Register(query, 0.0):
                raise RuntimeError('Could not register ' + query)
        self.listeners = (
            ('AddPlayerCreatedClientEvent', self._player_loaded),
            ('RemovePlayerAOIClientEvent', self._player_unloaded),
            ('AddEntityClientEvent', self._entity_loaded),
            ('RemoveEntityClientEvent', self._entity_unloaded),
            ('DimensionChangeFinishClientEvent', self._dimension_changed),
            ('GameRenderTickEvent', self._render_frame),
        )
        for event, handler in self.listeners:
            self.ListenForEvent(clientApi.GetEngineNamespace(), clientApi.GetEngineSystemName(),
                                event, self, handler)
        self._refresh_wearers()

    def _refresh_wearers(self):
        """根据当前维度的客户端实体重新登记穿戴者"""
        self.players.clear()
        self.entities.clear()
        for player_id in clientApi.GetPlayerList():
            if self.game.HasEntity(player_id):
                self._watch_player(player_id)
        for entity_id, data in clientApi.GetEngineActor().iteritems():
            if data['identifier'] != 'minecraft:item':
                self._watch_entity(entity_id)

    def _dimension_changed(self, args):
        """本地玩家切换维度完成后，重新读取当前维度的实体"""
        if args['playerId'] == clientApi.GetLocalPlayerId():
            self._refresh_wearers()

    def _player_loaded(self, args):
        """玩家模型加载完成后登记该玩家的护甲栏"""
        self._watch_player(args['playerId'])

    def _player_unloaded(self, args):
        """玩家离开客户端加载范围时移除其组件引用"""
        self.players.pop(args['playerId'], None)

    def _entity_loaded(self, args):
        """非玩家实体加载后登记其护甲纹饰组件"""
        if args['engineTypeStr'] != 'minecraft:item':
            self._watch_entity(args['id'])

    def _entity_unloaded(self, args):
        """实体从客户端移除时清理其组件引用"""
        self.entities.pop(args['id'], None)
        self.players.pop(args['id'], None)

    def _watch_player(self, player_id):
        """保存玩家的物品组件、查询变量组件和上次显示的编号"""
        self.players[player_id] = (
            self.factory.CreateItem(player_id),
            self.factory.CreateQueryVariable(player_id),
            [None] * len(QUERIES),
        )

    def _watch_entity(self, entity_id):
        """保存实体的自定义属性组件、查询变量组件和上次显示的编号"""
        self.entities[entity_id] = (
            self.factory.CreateModAttr(entity_id),
            self.factory.CreateQueryVariable(entity_id),
            [None] * len(QUERIES),
        )

    def _render_frame(self, args=None):
        """在渲染开始前更新玩家和非玩家实体的护甲纹饰"""
        for items, queries, previous in self.players.itervalues():
            armor = items.GetPlayerAllItems(self.armor_pos, True)
            self._apply_queries(queries, previous, map(item_trim_index, armor or EMPTY_ARMOR))
        for attrs, queries, previous in self.entities.itervalues():
            indices = attrs.GetAttr(TRIM_ATTR)
            if indices is not None or previous[0] is not None:
                self._apply_queries(queries, previous, EMPTY_TRIMS if indices is None else indices)

    def _apply_queries(self, queries, previous, indices):
        """只更新发生变化的护甲槽，编号为 0 时隐藏该槽的纹饰"""
        for slot, (query, index) in enumerate(zip(QUERIES, indices)):
            if previous[slot] != index:
                if not queries.Set(query, float(index)):
                    raise RuntimeError('Could not set ' + query)
                previous[slot] = index

    def Destroy(self):
        """卸载客户端系统时，取消事件监听并注销护甲查询变量"""
        for event, handler in self.listeners:
            self.UnListenForEvent(clientApi.GetEngineNamespace(), clientApi.GetEngineSystemName(),
                                  event, self, handler)
        for query in QUERIES:
            self.query_registry.UnRegister(query)
