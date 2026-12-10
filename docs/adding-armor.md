# 新增盔甲接入说明

新增一件可显示纹饰的盔甲，需要处理行为包物品、服务端登记、资源包图标、模型和 attachable。只登记物品 ID 不会生成模型或贴图。

## 1. 创建物品定义

在行为包中创建物品 JSON。物品必须使用盔甲槽位，并配置耐久与附魔组件。现有四件盔甲位于 `CustomArmorTrim_BP/items/`，可作为模板。

| 穿戴部位 | `minecraft:wearable.slot` | 服务端槽位名 | 查询变量 |
| --- | --- | --- | --- |
| 头盔 | `slot.armor.head` | `head` | `query.mod.customarmortrim_head` |
| 胸甲 | `slot.armor.chest` | `chest` | `query.mod.customarmortrim_chest` |
| 护腿 | `slot.armor.legs` | `legs` | `query.mod.customarmortrim_legs` |
| 靴子 | `slot.armor.feet` | `feet` | `query.mod.customarmortrim_feet` |

物品图标需要在 `CustomArmorTrim_RP/textures/item_texture.json` 中登记图集键，并在物品的 `minecraft:icon` 组件中引用。

## 2. 准备几何体

每件盔甲需要本体和纹饰两套几何体。纹饰几何体与本体使用相同的骨骼和立方体，每个立方体的 `inflate` 在本体基础上增加 `0.01`。

玩家版保留原版盔甲骨骼的 `parent` 和偏移动画。实体版除 `rightItem` 外移除骨骼 `parent`，用于原版通用盔甲骨骼。

如果新盔甲与现有四件盔甲使用相同轮廓，可以复用下表中的几何体：

| 部位 | 玩家本体 | 玩家纹饰 | 实体本体 | 实体纹饰 |
| --- | --- | --- | --- | --- |
| 头盔 | `geometry.custom_trim.black_helmet` | `geometry.custom_trim.black_helmet_trim` | `geometry.custom_trim.black_helmet_entity` | `geometry.custom_trim.black_helmet_entity_trim` |
| 胸甲 | `geometry.custom_trim.black_chestplate` | `geometry.custom_trim.black_chestplate_trim` | `geometry.custom_trim.black_chestplate_entity` | `geometry.custom_trim.black_chestplate_entity_trim` |
| 护腿 | `geometry.custom_trim.black_leggings` | `geometry.custom_trim.black_leggings_trim` | `geometry.custom_trim.black_leggings_entity` | `geometry.custom_trim.black_leggings_entity_trim` |
| 靴子 | `geometry.custom_trim.black_boots` | `geometry.custom_trim.black_boots_trim` | `geometry.custom_trim.black_boots_entity` | `geometry.custom_trim.black_boots_entity_trim` |

如果新盔甲使用独立模型，需要为玩家和实体分别提供本体、纹饰几何体，并保证纹饰贴图的 UV 与纹饰几何体一致。

## 3. 准备贴图

attachable 需要声明以下贴图：

- `default`：盔甲本体贴图；
- `enchanted`：附魔光效贴图；
- `trim_1` 至 `trim_198`：18 种图案与 11 种材料的纹饰贴图。

现有纹饰贴图位于：

```text
textures/entity/custom_trim/trim/humanoid/1.png
...
textures/entity/custom_trim/trim/humanoid/198.png
textures/entity/custom_trim/trim/humanoid_leggings/1.png
...
textures/entity/custom_trim/trim/humanoid_leggings/198.png
```

头盔、胸甲和靴子使用 `humanoid` 布局，护腿使用 `humanoid_leggings` 布局。

## 4. 创建两个 attachable

新盔甲需要实体版和玩家版两个 attachable。建议复制现有同部位文件后修改。

### 实体版

实体版 `description.identifier` 必须与物品 ID 完全一致，并包含：

- `geometry.default`：实体本体几何体；
- `geometry.trim`：实体纹饰几何体；
- 本体、附魔和全部纹饰贴图；
- `scripts.parent_setup`：隐藏会被盔甲占用的原版皮肤层；
- `scripts.pre_animation`：只在穿戴槽位使用该物品，并读取对应纹饰查询变量；
- 本体渲染控制器和对应部位的纹饰渲染控制器。

可复用的渲染控制器：

```text
controller.render.customarmortrim.base
controller.render.customarmortrim.head
controller.render.customarmortrim.chest
controller.render.customarmortrim.legs
controller.render.customarmortrim.feet
```

### 玩家版

玩家版 `description.identifier` 使用“物品 ID + `.player`”，并增加物品条件：

```json
{
  "item": {
    "<物品ID>": "query.owner_identifier == 'minecraft:player'"
  }
}
```

玩家版使用玩家本体与纹饰几何体，并挂载对应部位的偏移动画：

```json
{
  "animations": {
    "offset": "animation.armor.<部位>.offset"
  },
  "scripts": {
    "animate": ["offset"]
  }
}
```

`parent_setup` 和 `pre_animation` 仍需保留。主手或副手持物时，`pre_animation` 会把纹饰变量设为 `0`，避免手持状态显示纹饰层。

## 5. 登记服务端盔甲

物品必须登记到 CustomArmorTrim 服务端系统，之后才能通过 `apply_trim` 写入纹饰，也会被掉落锻造识别。

```python
import mod.server.extraServerApi as serverApi

system = serverApi.GetSystem('CustomArmorTrim', 'CustomArmorTrimServerSystem')
system.register_armor('your_mod:ruby_helmet', 'head')
```

| 参数 | 要求 |
| --- | --- |
| `item_id` | 带命名空间的完整物品 ID，例如 `your_mod:ruby_helmet` |
| `slot` | `head`、`chest`、`legs` 或 `feet` |
| `icon_prefix` | 可选。图集键前缀，末尾拼接材料名，例如 `ruby_trim_icon_helmet_gold`。省略时使用项目的部位图标。 |

重复登记同一物品 ID 时返回 `False`。参数格式错误时抛出 `ValueError`。登记应在 CustomArmorTrim 服务端系统初始化完成后执行。

## 6. 写入纹饰

登记后的盔甲可交给服务端的 `apply_trim`：

```python
result = system.apply_trim(armor_item, 'spire', 'gold')
```

该方法返回新的物品字典，不会修改传入的物品。处理内容包括：

1. 写入 `userData.Trim.Pattern` 和 `userData.Trim.Material`；
2. 保留耐久、附魔、`extraId` 和其他已有 NBT；
3. 更新 `customTips` 中的纹饰说明；
4. 根据槽位选择图标叠加层，并写入物品图标第 1 层。

图标叠加层使用现有图集键：

```text
custom_trim_icon_helmet_<材料>
custom_trim_icon_chestplate_<材料>
custom_trim_icon_leggings_<材料>
custom_trim_icon_boots_<材料>
```

对应贴图位于 `textures/items/custom_trim/trim/<部位>_<材料>.png`。轮廓相同的新盔甲可以复用这些叠加层。

## 7. 验证

完成接入后依次检查：

1. 物品能正常放入对应护甲槽；
2. 未写入 `Trim` 时只显示盔甲本体；
3. 写入有效组合后，本体上显示正确图案和材料颜色；
4. 玩家、僵尸、骷髅、盔甲架及其他可穿戴该物品的实体显示一致；
5. 换装和卸下后，对应查询变量归零；
6. 实体重新加载、切换维度和多人视角下显示正常；
7. 附魔盔甲的纹饰层保留光效；
8. 背包图标第 1 层显示正确材料颜色；
9. 再次应用纹饰后，物品说明中只保留一段最新纹饰说明；
10. 写入纹饰后，原有耐久、附魔和其他 NBT 仍然保留。

## 接入现有模组

将 `CustomArmorTrimScripts` 放在现有行为包根目录，与模组自己的脚本包并列，两个包各自保留 `modMain.py`。将所用的纹饰贴图和共享渲染控制器放入现有资源包。只打包自己的装备时，设置 `EnableExampleArmor = False`，并省略示例盔甲的物品定义、模型和图标。

启用 `EnableDroppedSmithing` 后，可以通过 `register_transform(base, addition, template, build_result, can_transform=None)` 登记额外顶面配方。前三个参数为互不相同的物品 ID；`build_result(base_item)` 返回成品物品字典；`can_transform(base_item)` 可限制底材。顶面每次消耗一件底材、一份材料和一份模板，先匹配升级，再匹配纹饰。

已有持久化物品事务的模组可调用 `configure_drop_transaction(transact, eligible, available)`。`eligible(entity_id)` 检查掉落物，`available(dimension, block)` 检查工位，`transact(dimension, block, inputs, result, kind)` 负责扣料及成品交付。`inputs` 按底材、模板、材料排列，每项为 `(entity_id, item_dict, position)`；`kind` 为 `trim` 或 `upgrade`。

## 修改纹饰表

`trim.py` 中的 `PATTERNS` 和 `MATERIALS` 同时决定编号、贴图、图标叠加层和物品说明。调整顺序会改变全部编号，需要重新生成 396 张穿戴纹饰贴图、44 张图标叠加层、图集和渲染控制器。
