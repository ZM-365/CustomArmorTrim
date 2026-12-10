# -*- coding: utf-8 -*-

from mod.common.mod import Mod
import mod.client.extraClientApi as clientApi
import mod.server.extraServerApi as serverApi
from CustomArmorTrimScripts.modCommon import modConfig


@Mod.Binding(name=modConfig.ModName, version=modConfig.ModVersion)
class CustomArmorTrimMod(object):

    def __init__(self):
        """创建模组实例；双端系统由各自的初始化回调注册"""
        pass

    @Mod.InitServer()
    def CustomArmorTrimServerInit(self):
        """向引擎注册服务端纹饰系统"""
        serverApi.RegisterSystem(
            modConfig.ModName,
            modConfig.ServerSystemName,
            modConfig.ServerSystemClsPath
        )

    @Mod.DestroyServer()
    def CustomArmorTrimServerDestroy(self):
        """服务端模组卸载回调，当前无额外清理"""
        pass

    @Mod.InitClient()
    def CustomArmorTrimClientInit(self):
        """向引擎注册客户端纹饰系统"""
        clientApi.RegisterSystem(
            modConfig.ModName,
            modConfig.ClientSystemName,
            modConfig.ClientSystemClsPath
        )

    @Mod.DestroyClient()
    def CustomArmorTrimClientDestroy(self):
        """客户端模组卸载回调，当前无额外清理"""
        pass
