#!/bin/bash
# macOS 打包脚本 - 生成 .app 应用
# 使用方法: chmod +x build_macos.sh && ./build_macos.sh

set -e

echo "=== macOS 打包脚本 ==="

# 安装依赖
pip3 install requests beautifulsoup4 lxml pyinstaller

# 打包 .app
pyinstaller --noconfirm \
    --windowed \
    --onefile \
    --name "t66y_magnet_crawler" \
    t66y_magnet_crawler_gui.py

echo ""
echo "=== 打包完成 ==="
echo "生成的应用: dist/t66y_magnet_crawler (Unix可执行文件)"
echo "双击即可运行，无需安装 Python"
