# CustomArmorTrim

CustomArmorTrim 是面向网易《我的世界》基岩版 1.21.130 的盔甲纹饰扩展。模组提供四件纯黑盔甲，并让这些盔甲使用原版 `userData.Trim` NBT 保存图案与材料；玩家和其他可穿戴盔甲的实体都能显示对应纹饰。

模组包含行为包 `CustomArmorTrim_BP` 和资源包 `CustomArmorTrim_RP`。运行脚本使用 Python 2.7，资源生成脚本使用 Python 3 与 Pillow。

## 功能

- 提供纯黑头盔、胸甲、护腿和靴子。
- 支持 18 种原版纹饰图案与 11 种原版纹饰材料，共 198 种组合。
- 使用原版 `userData.Trim` 保存纹饰，结构与原版盔甲一致。
- 玩家穿戴时由客户端读取护甲栏并更新纹饰。
- 非玩家实体穿戴时由服务端读取护甲栏，将纹饰编号同步到客户端后渲染。
- 背包图标使用第 1 层显示材料颜色的纹饰叠加图。
- 物品说明显示图案与材料名称。
- 可在锻造台上方通过掉落物完成纹饰锻造。
- 可登记其他模组的盔甲物品，使其接入纹饰写入和掉落锻造。

## 安装

1. 将 `CustomArmorTrim_BP` 与 `CustomArmorTrim_RP` 放入网易开发版的 `development_behavior_packs` 和 `development_resource_packs` 目录，或通过开发工具导入。
2. 在世界设置中同时启用行为包和资源包。
3. 进入世界后，可在创造模式物品栏的装备分类中找到四件纯黑盔甲。

两个包必须同时启用。缺少资源包时，盔甲模型、贴图和纹饰层无法显示；缺少行为包时，物品定义、纹饰写入和实体同步不会运行。

## 使用

### 掉落物锻造

启用 `CustomArmorTrim_BP/CustomArmorTrimScripts/modCommon/modConfig.py` 中的 `EnableDroppedSmithing` 后，把以下三类物品丢在同一个锻造台上方：

1. 一件已登记的盔甲；
2. 一张原版盔甲纹饰锻造模板；
3. 一份与模板对应的原版纹饰材料。

模组会各消耗一件输入，在锻造台上方生成带纹饰的盔甲，并返还输入堆叠中的剩余物品。成品拾起后再次丢下，可以继续更换图案或材料。

### 纹饰数据

纹饰保存在物品的 `userData.Trim` 中：

```python
'userData': {
    'Trim': {
        'Pattern': {'__type__': 8, '__value__': 'spire'},
        'Material': {'__type__': 8, '__value__': 'gold'},
    },
}
```

`Pattern` 和 `Material` 都是 NBT 字符串。可用图案和材料及其顺序定义在 `CustomArmorTrimScripts/modCommon/trim.py`。未知组合、缺失字段或空物品不会显示纹饰。

## 渲染流程

玩家与其他实体使用不同的读取路径，最终都在客户端渲染帧回调中更新 Molang 查询变量。

- **玩家：**客户端在 `GameRenderTickEvent` 中通过 `GetPlayerAllItems` 读取四个护甲槽，再从每件盔甲的 `userData.Trim` 取得纹饰编号。
- **非玩家实体：**服务端在 `OnScriptTickServer` 中通过 `GetEntityItem` 读取已加载实体的四个护甲槽。纹饰编号变化时，通过实体自定义属性 `customarmortrim_entity_armor` 同步；客户端在渲染帧中读取该属性。
- **显示：**编号写入 `query.mod.customarmortrim_head`、`chest`、`legs` 和 `feet`。对应渲染控制器在编号大于 0 时，用外扩 `0.01` 的纹饰几何体叠加透明贴图。
- **缓存：**客户端通过玩家、实体和维度切换事件维护已加载穿戴者，只在编号变化时写入查询变量。

服务端不会按实体类型过滤。实体能否显示纹饰，取决于它是否实际穿戴了带有效 `Trim` NBT 的盔甲，以及引擎是否在它身上渲染该盔甲的 attachable。

## 目录

```text
CustomArmorTrim/
├── CustomArmorTrim_BP/
│   ├── entities/                 行为包实体目录
│   ├── items/                    四件盔甲的物品定义
│   ├── manifest.json
│   └── CustomArmorTrimScripts/
│       ├── modClient/            客户端登记与渲染帧更新
│       ├── modCommon/            配置、纹饰表和 NBT 解析
│       ├── modServer/            纹饰写入、实体同步和掉落锻造
│       └── modMain.py            双端系统入口
├── CustomArmorTrim_RP/
│   ├── attachables/              玩家版与实体版盔甲
│   ├── models/entity/            本体与纹饰几何体
│   ├── render_controllers/       本体与纹饰渲染控制器
│   ├── texts/                    中英文名称
│   ├── textures/entity/          盔甲本体与 396 张纹饰贴图
│   ├── textures/items/           背包图标与 44 张图标叠加层
│   └── textures/item_texture.json
├── docs/
│   └── adding-armor.md           新增盔甲接入说明
└── generate_assets.py            资源生成脚本
```

## 资源生成

`generate_assets.py` 从一份原版资源包生成物品定义、模型、贴图、attachable、渲染控制器、图标图集和语言文件：

```bash
python3 generate_assets.py /path/to/vanilla_resource_pack
```

原版资源包目录需要包含：

- `models/entity/player_armor.json`
- `textures/models/armor/iron_1.png`
- `textures/models/armor/iron_2.png`
- `textures/items/iron_helmet.png` 等四张盔甲图标
- `textures/trims/` 下的图案、图标遮罩和材料调色板

生成脚本会覆盖 `CustomArmorTrim_BP/items` 与 `CustomArmorTrim_RP` 中由脚本管理的资源。修改 `PATTERNS`、`MATERIALS` 或其顺序后，需要重新生成全部纹饰贴图和图集。

## 接入其他盔甲

服务端提供 `register_armor(item_id, slot, icon_prefix=None)`，用于登记可写入纹饰的盔甲物品。新增盔甲还需要对应的物品、图标、模型和 attachable。完整步骤见 [新增盔甲接入说明](docs/adding-armor.md)。

## 配置

运行配置位于 `CustomArmorTrim_BP/CustomArmorTrimScripts/modCommon/modConfig.py`：

| 配置 | 作用 |
| --- | --- |
| `ModName` | 模组绑定名称和系统命名空间 |
| `ModVersion` | 模组版本 |
| `ServerSystemName` / `ServerSystemClsPath` | 服务端系统注册信息 |
| `ClientSystemName` / `ClientSystemClsPath` | 客户端系统注册信息 |
| `EnableDroppedSmithing` | 是否启用锻造台掉落物玩法 |
| `EnableExampleArmor` | 是否登记包内示例盔甲；嵌入现有模组时可关闭 |
