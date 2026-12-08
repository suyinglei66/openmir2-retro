# OpenMir2 复古雷霆三合一本地开发版

以 OpenMir2 C# 服务端、浏览器客户端和独立数据库实现的本地传奇开发工程。**三件同名、同等级装备尝试升级，独立 10% 成功；失败消耗全部三件，成功获得一件高一级成品。** 不收金币、元宝，没有十次保底。

三职业共 27 个装备系列、270 条配方，支持原装备升级至 +10。已在 Windows 实际验证登录、入图、移动、穿戴、NPC 菜单、成功/失败合成、重登与正常停服重启后的存档。

## 下载这两部分

1. **源码**：本仓库的 Code → Download ZIP，解压；或 `git clone https://github.com/suyinglei66/openmir2-retro.git`。
2. **地图和美术**：[v0.1.0 Releases](https://github.com/suyinglei66/openmir2-retro/releases/tag/v0.1.0)，下载 `retro-resources-v0.1.0.zip`。安装脚本也可自动下载。

GitHub 自动生成的 “Source code (zip)” **不包含 Releases 附件**。资源 ZIP 应解压到项目根目录，形成 `web-client/assets/web/` 和 `web-client/vendor/mirserver-data/`，不要多套一层目录。SHA-256 和来源记录在 [retro/resources.json](retro/resources.json)。

## Windows x64 安装

先安装 **Python 3.11+** 和 **Node.js 22.12+ 或 24 LTS（含 npm）**，打开新的 PowerShell，进入项目根目录：

```powershell
$env:PYTHONUTF8='1'
python retro/install_windows.py
```

若已手动下载资源：

```powershell
python retro/install_windows.py --resources "D:\Downloads\retro-resources-v0.1.0.zip"
```

安装器下载并验证固定版本的 .NET 8 SDK、.NET 10 SDK 和 MariaDB，准备地图与配置，从源码编译服务端、网关和浏览器客户端，创建**没有旧账号和旧角色**的本机数据库。需要网络访问 GitHub、微软、MariaDB、NuGet 和 npm；首次安装会下载较多依赖。

安装后双击根目录 **启动雷霆三合一.cmd**，打开 <http://127.0.0.1:18800/play.html>，自行注册账号、创建角色。结束时双击 **停止游戏.cmd**，等待角色保存。**查看状态.cmd** 显示组件状态。新安装没有开发者的试玩账号。

数据库端口为本机 33316，网页端口为本机 18800。数据库口令每台电脑随机生成，私有运行数据在被 Git 忽略的 `web-client/.runtime/`，请自行保管。

[给 AI 的完整安装说明](AI_INSTALL.md) · [合成实现与 NPC 坐标](retro/README.md) · [运行验收记录](retro/VALIDATION.md) · [公开安装验证](retro/PUBLISH_VALIDATION.md)

## 代码目录

| 目录 | 内容 |
| --- | --- |
| `src/` | 完整 OpenMir2 C# 引擎源码及兼容补丁 |
| `web-client/apps/web/` | TypeScript 浏览器客户端 |
| `web-client/services/web-gateway/` | .NET 10 WebSocket 协议网关 |
| `sql/` | 游戏内容及已去除历史记录的账号、角色库表结构 |
| `retro/` | 合成内容、生成器、Windows 安装和运行适配 |
| `retro-tests/` | 22 项真实合成与脚本分发回归 |
| Releases 资源 ZIP | 地图、当前候选美术和上游世界配置 |

引擎只保留根目录 `src/` 一份实际源码。安装器为兼容上游工具创建 `web-client/vendor/openmir2/src` 与 `sql` 目录联接。资源、运行产物和私人数据不进入 Git 历史。

## 验证与当前边界

- 合成回归 22 项、前端回归 32 项、网关协议回归及生产构建通过。
- 实际 NPC 的成功、失败合成已逐次核对扣三件与发成品，重登和停服重启后保存正确。
- Python 完整回归尚有 13 项失败、5 项错误，涉及资源完整性、固定路线与 Docker/python3 环境假设。
- 当前是**可本地入图和合成的开发版**。部分地图背景、怪物、进阶装备外观、技能图标仍缺帧，小地图有缺帧提示，音频尚未完整导入。资源上传不代表补齐全部缺失素材。
- 充值、元宝商铺按钮关闭，运行目录过滤商业商人和全局脚本；全世界任务、掉落经济、长期平衡、全部战斗技能和城战尚未逐项验收。

## 来源与许可

OpenMir2 的原 MIT [LICENSE](LICENSE) 保留。第三方客户端和资源按各自上游条款使用，本仓库不额外授予第三方素材权利。

- [DwBeta/OpenMir2](https://github.com/DwBeta/OpenMir2)：服务端基础。
- [DwBeta/MirServer](https://github.com/DwBeta/MirServer)：`f38deae64c521a28f8e0d86f2bf24d4ba7c9ea5c` 世界数据。
- [c2kaka/mir2](https://github.com/c2kaka/mir2)：`8687d2c817bc38d8c4f309e1861af9352ed28aaf` 浏览器客户端与引擎兼容实现。
- [Zombieliu/mir2](https://github.com/Zombieliu/mir2)：`45871e4870359b77a3a5af6dbe38c532ceaee6d5` 候选 PNG。

本仓库不包含卓曜商业服务端及开发者个人账号、角色存档、数据库口令或测试凭据。
