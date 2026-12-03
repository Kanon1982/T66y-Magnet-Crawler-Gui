# ！！！已失效！！！

# T66y 磁力链接爬虫

跨平台 BT 磁力链接爬虫工具，支持 Windows / macOS / Linux，提供命令行版和 GUI 图形界面版。

## 功能特性

- 6 大板块爬取：亞洲無碼、亞洲有碼、歐美、動漫、國產、中字原創區
- 下载量过滤：只保存超过指定下载量的帖子磁力
- 日期过滤：按页数或按天数爬取（二选一）
- 破解版过滤：可选包含或排除破解版/破坏版
- 磁力提取：三级提取策略，支持从 rmdown 链接中提取真实 BT info_hash
- 断点续爬：自动记录已爬帖子，中断后可继续
- 纯净输出：每行一个磁力链接，可直接导入 BT 客户端

## 下载使用

### 方式一：直接下载可执行文件（推荐）

前往 [Releases](../../releases) 页面，下载对应平台的文件：

| 平台 | 文件名 | 说明 |
|------|--------|------|
| Windows | `t66y_magnet_crawler_windows_x64.exe` | 双击运行，无需安装 Python |
| macOS | `t66y_magnet_crawler_macos_arm64` | macOS (M1/M2/M3) 原生支持 |
| Linux | `t66y_magnet_crawler_linux_x64` | 双击或命令行运行 |

> macOS 用户首次运行可能需要在终端执行 `chmod +x t66y_magnet_crawler_macos_arm64` 添加执行权限。

### 方式二：从源码运行

需要 Python 3.10+，脚本会自动安装依赖。

```bash
python t66y_magnet_crawler_gui.py
```

首次运行会自动安装 `requests`、`beautifulsoup4`、`lxml`。

## GUI 使用说明

运行后会弹出图形界面，操作流程：

```
1. 选择板块          → 亞洲有碼原創區 / 亞洲無碼原創區 / ...
2. 输入最低下载量    → 0 = 不限
3. 选择爬取方式      → 按页数 / 按天数（二选一）
4. 输入页数或天数    → 根据上一步的选择输入
5. 选择是否排除破解版 → 包含 / 排除
6. 点击「开始爬取」
```

### GUI 按钮说明

| 按钮 | 功能 |
|------|------|
| 开始爬取 | 启动爬虫，后台运行 |
| 停止 | 停止当前爬取任务（最多 0.5 秒内响应） |
| 清空日志 | 清除日志区域内容 |
| 打开项目目录 | 用系统文件管理器打开当前目录 |
| 打开 magnets | 打开磁力链接输出文件夹 |
| 清除缓存 (?) | 删除断点记录，下次从头爬取（悬浮问号查看说明） |

### 输出文件

爬取完成后，`magnets/` 文件夹下生成两个文件：

| 文件 | 内容 |
|------|------|
| `板块名_magnets.txt` | 详细版：带标题、下载量、日期、URL |
| `板块名_pure_magnets.txt` | 纯净版：每行一个磁力链接，无其他信息 |

日志区最后一行会以红色文字显示保存路径。

## 命令行版使用说明

`t66y_magnet_crawler.py` 支持交互式和命令行参数两种模式。

### 交互式模式

```bash
python t66y_magnet_crawler.py
```

按提示依次输入板块、下载量、爬取方式等参数。

### 命令行参数模式

```bash
python t66y_magnet_crawler.py --forum 2 --pages 5 --min-dl 50 --no-crack
```

| 参数 | 说明 | 示例 |
|------|------|------|
| `--forum` | 板块编号 (1-6)，0=全部 | `--forum 2` |
| `--min-dl` | 最低下载量阈值 | `--min-dl 50` |
| `--pages` | 按页数爬取 | `--pages 5` |
| `--days` | 按天数爬取（与 --pages 二选一） | `--days 2` |
| `--no-crack` | 排除破解版（不加则包含） | `--no-crack` |
| `--proxy` | 代理地址 | `--proxy http://127.0.0.1:7890` |
| `--cookie` | Cookie | `--cookie "xxx=yyy"` |

### 板块编号对照

| 编号 | 板块名称 |
|------|---------|
| 1 | 亞洲無碼原創區 |
| 2 | 亞洲有碼原創區 |
| 3 | 歐美原創區 |
| 4 | 動漫原創區 |
| 5 | 國產原創區 |
| 6 | 中字原創區 |
| 0 | 全部板块 |

## 从源码构建可执行文件

如果需要自行打包，项目提供了三个平台的构建脚本：

### Windows

```powershell
powershell -ExecutionPolicy Bypass -File build_windows.ps1
```

### Linux

```bash
chmod +x build_linux.sh
./build_linux.sh
```

### macOS

```bash
chmod +x build_macos.sh
./build_macos.sh
```

### GitHub Actions 自动构建

项目包含三个 GitHub Actions workflow，推送到 GitHub 后自动触发打包：

| Workflow 文件 | 平台 | 产物 |
|--------------|------|------|
| `.github/workflows/build-windows.yml` | Windows x64 | `t66y_magnet_crawler_windows_x64.exe` |
| `.github/workflows/build-macos.yml` | macOS ARM64 | `t66y_magnet_crawler_macos_arm64` |
| `.github/workflows/build-linux.yml` | Linux x64 | `t66y_magnet_crawler_linux_x64` |

也可在仓库 Actions 页面手动触发（Run workflow）。

## 文件结构

```
T66y-Magnet-Crawler-Gui/
├── t66y_magnet_crawler.py          # 命令行版爬虫
├── t66y_magnet_crawler_gui.py      # GUI 版爬虫（跨平台）
├── build_windows.ps1               # Windows 打包脚本
├── build_linux.sh                  # Linux 打包脚本
├── build_macos.sh                  # macOS 打包脚本
├── .github/workflows/
│   ├── build-windows.yml           # GitHub Actions - Windows
│   ├── build-macos.yml             # GitHub Actions - macOS
│   └── build-linux.yml             # GitHub Actions - Linux
└── README.md                       # 本文档
```

运行后自动生成的文件：

```
├── magnets/                        # 磁力链接输出目录
│   ├── 板块名_magnets.txt          # 详细版
│   └── 板块名_pure_magnets.txt     # 纯净版
└── crawler_record.json             # 断点续爬记录
```

## 环境要求

- Python 3.10+
- 依赖：`requests`、`beautifulsoup4`、`lxml`（首次运行自动安装）
- Linux 需额外安装 `python3-tk`（脚本自动处理）

## 常见问题

### Q: 运行 GUI 报错 `No module named 'tkinter'`？

Windows：使用 Python 官方安装包，安装时勾选 "tcl/tk and IDLE"。

Linux：`sudo apt install python3-tk`

### Q: 爬取时出现 `WARNING 请求异常`？

网络波动导致个别帖子请求失败，脚本会自动重试 3 次。重试仍失败的帖子会在下次运行时自动补爬。

### Q: 下载量显示 `--` 的帖子会不会下载？

不会。`--` 视为 0，低于下载量阈值的帖子会被过滤。

### Q: 如何重新从头爬取？

点击 GUI 中的「清除缓存」按钮，删除断点记录后重新运行即可。

### Q: 磁力链接怎么使用？

复制 `板块名_pure_magnets.txt` 中的磁力链接，粘贴到 BT 客户端（如 qBittorrent、迅雷等）即可下载。
