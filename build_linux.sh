#!/bin/bash
# Linux 打包脚本 - 生成可执行文件
# 使用方法: chmod +x build_linux.sh && ./build_linux.sh

set -e

echo "=== Linux 打包脚本 ==="

# 安装 tkinter (Linux 需要单独装)
sudo apt-get update -qq
sudo apt-get install -y python3-tk python3-dev

# 安装 Python 依赖
pip3 install requests beautifulsoup4 lxml pyinstaller

# 打包
pyinstaller --noconfirm \
    --windowed \
    --onefile \
    --name "t66y_magnet_crawler" \
    t66y_magnet_crawler_gui.py

echo ""
echo "=== 打包完成 ==="
echo "生成的文件: dist/t66y_magnet_crawler"
echo "双击或 ./dist/t66y_magnet_crawler 即可运行，无需安装 Python"
