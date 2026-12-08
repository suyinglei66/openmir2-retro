# AI 安装指引：Windows 本地雷霆三合一

目标是从本仓库源码和 Releases 资源重建游戏，供本机注册账号、入图和合成。规则固定为每次独立 10% 成功、失败消耗三件材料，不可为了测试改成必成。

## 1. 环境

使用 Windows x64、Python 3.11+、Node.js 22.12+ 或 24 LTS（含 npm）。依赖从官方站点下载，不要求 Docker、Delphi 或 C++ 编译环境。本项目引擎是 C#。

克隆或解压源码到可写目录。保留既有存档，不向现有生产库导入新 SQL。私有 `.runtime/` 和其中的口令、账号不提交公共仓库。默认仅监听本机回环地址。

## 2. 资源

读取 `retro/resources.json` 中的 URL、大小和 SHA-256。Releases 附件为 `retro-resources-v0.1.0.zip`，Code → Download ZIP 不包含该附件。

安装器可自动下载，也可使用 `--resources` 指向已经下载的 ZIP。校验不一致时重新下载，不能跳过校验。ZIP 直接解压到根目录，结构应为：

```text
src/
sql/
retro/
web-client/
  apps/
  services/
  assets/web/
  vendor/mirserver-data/
```

## 3. 安装

根目录 PowerShell：

```powershell
$env:PYTHONUTF8='1'
python --version
node --version
python retro/install_windows.py
```

手动下载的资源：

```powershell
python retro/install_windows.py --resources "D:\Downloads\retro-resources-v0.1.0.zip"
```

安装器验证资源、建立根源码目录联接、生成 270 条配方、准备世界配置与随机数据库口令，下载并校验 .NET 8.0.428、.NET 10.0.404、MariaDB 10.11.15，编译六个服务、MySQL 插件及网关，执行 `npm ci` 和生产构建，最后创建空账号/角色库并导入游戏内容和新装备。

固定版本依赖 URL 和 SHA-256 在 `retro/install_windows.py`。需访问微软、MariaDB、GitHub、NuGet 和 npm。有合法网络代理时可设置 `HTTPS_PROXY`/`HTTP_PROXY`，不把开发电脑代理端口写成所有人的默认值。

`--prepare-only` 仅准备文件，不编译或创建数据库。文件准备成功不等于游戏运行成功。

发现本机 33316 端口被占用，或未标记的数据库目录已经存在时，安装器会停止。应保留数据并检查，不通过删除旧数据库来绕过检查。完整初始化标记存在时不重新导入数据库。

## 4. 启动和验收

双击 `启动雷霆三合一.cmd`。命令行入口：

```powershell
python retro/windows_runtime.py start
python retro/windows_runtime.py status
```

打开 <http://127.0.0.1:18800/play.html>。新安装没有预设试玩账号，在页面注册后创建角色。打开背包双击装备穿戴，点击地图移动，走到 NPC 相邻一格再点击对话。

战士/法师/道士合成师：

| 地图 | 坐标 |
| --- | --- |
| 边界村，地图 0 | 290,612 / 292,612 / 294,612 |
| 银杏村，地图 0 | 648,626 / 650,626 / 652,626 |
| 盟重，地图 3 | 330,330 / 332,330 / 334,330 |

选择装备、等级，再二次确认；文案应显示 10% 和失败消耗三件。实际验收逐次核对材料减少 3，成功才增加 1 件成品，重登后物品保存正确。连续失败不会增加下一次成功率，没有第十次保底。

不要向正式角色注入测试装备。需要夹具时单独创建测试账号，验证后清理其测试物品。`retro/live_fusion_probe.mjs` 是开发协议探针，依赖私有测试凭据，不是新用户启动必需步骤。

逻辑回归：

```powershell
$env:DOTNET_ROOT=(Resolve-Path .tools/dotnet).Path
& "$env:DOTNET_ROOT/dotnet.exe" run --project retro-tests/RetroTests.csproj -c Release
cd web-client
npm run test:web
```

## 5. 停服和排查

双击 `停止游戏.cmd`，或执行 `python retro/windows_runtime.py stop`。先断开网关、等待角色保存，再停引擎和数据库。不要批量结束所有 dotnet 进程。

存档在 `web-client/.runtime/`，日志在其 `logs/`。备份整个私有运行目录并自行保管；公开发布只包含源码、公开资源和安装说明。

启动失败先检查相应服务日志，不删除数据库或去掉认证来让启动通过。初始化中断留下未标记数据库时，先备份并检查已有数据再恢复。

## 6. 报告范围

当前候选资源仍有地图和外观缺帧，技能图标、音频未齐。完整自动化套件尚有未通过项。开发电脑验证见 `retro/VALIDATION.md`，公开安装准备验证见 `retro/PUBLISH_VALIDATION.md`；只报告实际执行和观察到的结果。
