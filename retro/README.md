> 本文记录原开发电脑的验收情况；新电脑安装以根目录 README.md 和 AI_INSTALL.md 为准。公开仓库不含开发者账号、个人存档或 SDK。

# 本地复古雷霆三合一开发版

本机已接通 OpenMir2 服务端、独立 MariaDB、WebSocket 网关和浏览器客户端，可注册、创建角色并进入游戏。此目录是基于公开源码实现的本地开发版，没有取得或合并卓曜商业服务端脚本。

## 合成规则

- 三件同名、同等级的背包装备，尝试合成一件高一级装备。
- **每次独立 10% 成功；失败消耗全部三件材料，成功扣三件并发一件成品。** 连续失败不会增加下次概率，也没有十次保底。
- 金币费用为 0，不收元宝。NPC 会在提交前再次显示成功率和材料损失说明。
- 三职业共 27 个装备系列，原装备 → +1 → … → +10，共 270 条配方。
- 材料的额外强化、幸运及剩余持久不继承，成品使用对应等级模板。
- 材料不足、角色死亡/交易中、配置缺失、成品无法生成等拒绝条件不扣材料。穿戴和仓库中的装备不计入。
- 正常概率失败会消耗三件；不能把“配置拒绝”和“合成失败”混为一谈。

每升一级，对应职业的攻击/魔法/道术上限加 1；衣服和头盔每两级增加 1 点防御及魔御上限。数值还需要长时间试玩调整。

## 本机运行

在项目根目录双击 `启动雷霆三合一.cmd`，启动数据库、六个游戏服务和浏览器网关，并打开：

http://127.0.0.1:18800/play.html

此启动入口复用已准备的运行目录和存档，不重新导入数据库。停止时双击 `停止游戏.cmd`，先断开网页连接、保存角色，再关闭服务和数据库。`查看状态.cmd` 显示各服务状态。不要直接关闭数据库进程。

所有运行数据位于 `web-client/.runtime/`，运行日志在其 `logs/`，验收报告在 `reports/`。数据库监听本机 33316，游戏网页监听本机 18800，均用于本地游玩。

本机已准备 .NET 8、.NET 10 和 MariaDB；启动器使用本机 Python 3。此目录仍是开发工程，跨电脑复制与发布包安装需要另外整理依赖和资源，不能只复制 CMD 文件。

## 游戏入口

可自行注册账号、创建三职业角色。初始木剑、布衣等物品在背包，双击穿戴，鼠标在地图移动，走到 NPC 相邻一格再点击对话。

战士、法师、道士合成师分别位于：

| 地图 | 三个合成师坐标 |
| --- | --- |
| 比奇大地图（0），边界村 | 290,612 / 292,612 / 294,612 |
| 比奇大地图（0），银杏村 | 648,626 / 650,626 / 652,626 |
| 盟重大地图（3） | 330,330 / 332,330 / 334,330 |

玛法向导在边界村 286,612、银杏村 646,626。六个经典 BOSS 使用本次提供的装备掉落表。

关闭服务端充值和元宝商铺按钮，固定免费游戏模式；运行目录过滤含充值、赞助、人民币、会员、GAMEGOLD、GAMEPOINT、WEBBROWSER 的商人脚本，并替换商业全局函数。完整任务、掉落经济和所有支线仍需继续试玩审核。

## 源码与重建

| 路径 | 用途 |
| --- | --- |
| `src/Modules/ScriptEngine/EquipmentFusion.cs` | 10% 随机判定、扣三件、成功发成品 |
| `src/Modules/ScriptEngine/Consts/ExecutionCode.cs` | FUSE3 指令编号 |
| `src/Modules/ScriptEngine/Processings/ExecutionProcessingSys.cs` | NPC 指令接入 |
| `retro/generate_content.py` | 生成装备 SQL、NPC、掉落与配方 |
| `retro/content/` | 270 条配方及游戏内容 |
| `retro/windows_runtime.py` | Windows 本机准备、构建、启动、状态与正常停服 |
| `retro/import_mirror_assets.py` | 公开 PNG 候选资源导入及来源记录 |
| `web-client/apps/web/` | 浏览器客户端 |
| `web-client/services/web-gateway/` | 浏览器与 OpenMir2 协议适配 |
| `retro-tests/` | 真实合成代码和 NPC 分发器回归测试 |
| `upstream-baseline.json` | 原始源码 SHA-256 基线 |

`web-client/vendor/openmir2/src` 是指向本项目 `src` 的目录联接，只有一份实际引擎代码。原始下载目录 OpenMir2 保留。运行配置由脚本生成，不用手工修改数据库连接串代替重建步骤。

本机已有准备完成的数据库、基础地图和导出图片。源码重编译命令：

```powershell
python retro/generate_content.py
python retro/windows_runtime.py build
python retro/windows_runtime.py prepare
```

修改前端后，在 `web-client` 执行 `npm run build`；需要 Node.js 20.19+ 或 22.12+。网关使用 .NET 10，游戏引擎使用 .NET 8。具体已完成与未覆盖的验证见 `VALIDATION.md`。

## 资源边界

目前使用公开 PNG 镜像的候选美术和可读文字 HUD。已能显示村庄地形、人物、NPC、背包和基础装备；地图图库为部分帧，部分地区、怪物、进阶装备外观和技能图标仍可能缺图。没有完成全音频导入，也没有完成原版客户端逐像素复刻。导出 570 张地图配置不等于所有地图美术完整。

当前定位为**能进入游戏并实际合成的本地开发版**；完整世界内容、长期平衡、全部技能/任务/城战和跨电脑安装尚未全部验收。

## 来源

- 引擎：[DwBeta/OpenMir2](https://github.com/DwBeta/OpenMir2)，原许可证保留。
- 基础数据：[DwBeta/MirServer](https://github.com/DwBeta/MirServer)，提交 `f38deae64c521a28f8e0d86f2bf24d4ba7c9ea5c`。
- 浏览器客户端和引擎兼容实现：[c2kaka/mir2](https://github.com/c2kaka/mir2)，提交 `8687d2c817bc38d8c4f309e1861af9352ed28aaf`。
- 公开 PNG 候选资源：[Zombieliu/mir2](https://github.com/Zombieliu/mir2)，提交 `45871e4870359b77a3a5af6dbe38c532ceaee6d5`。导入报告保留来源与缺帧信息。
- 本次新增合成实现、配方、NPC、掉落和 Windows 运行适配。
