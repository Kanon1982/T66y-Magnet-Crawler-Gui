#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
论坛 BT 磁力链接爬虫 - 跨平台 GUI 版本 (Windows / macOS / Linux)

自动安装依赖: 首次运行会自动检测并安装 requests, beautifulsoup4, lxml, tkinter
运行: python t66y_magnet_crawler_gui.py
"""

import os
import re
import sys
import platform
import subprocess
import time
import json
import html
import queue
import random
import logging
import threading
from datetime import datetime, timedelta
from urllib.parse import urljoin, urlparse, parse_qs


# ============================================================
# 平台检测
# ============================================================

IS_WINDOWS = sys.platform == "win32"
IS_MACOS = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")

PLATFORM_NAME = "Windows" if IS_WINDOWS else "macOS" if IS_MACOS else "Linux"


def _platform_fonts():
    """返回当前平台的等宽字体和中文字体"""
    if IS_WINDOWS:
        return ("Consolas", "Microsoft YaHei")
    elif IS_MACOS:
        return ("Menlo", "PingFang SC")
    else:
        return ("DejaVu Sans Mono", "WenQuanYi Micro Hei")


MONO_FONT, CJK_FONT = _platform_fonts()


# ============================================================
# 依赖自动安装
# ============================================================

def _ensure_dependencies():
    """检测并自动安装第三方依赖 (含 Linux 上的 tkinter)"""
    required = {
        "requests": "requests",
        "bs4": "beautifulsoup4",
        "lxml": "lxml",
    }
    missing = []
    for module, package in required.items():
        try:
            __import__(module)
        except ImportError:
            missing.append(package)

    if missing:
        print(f"[{PLATFORM_NAME}] 正在安装依赖: {', '.join(missing)} ...")
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", *missing],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"[{PLATFORM_NAME}] 依赖安装完成")


def _ensure_tkinter():
    """Linux 上可能需要单独安装 python3-tk"""
    try:
        import tkinter
    except ImportError:
        if IS_LINUX:
            print(f"[Linux] 正在安装 tkinter (python3-tk) ...")
            subprocess.check_call(
                ["sudo", "apt-get", "install", "-y", "python3-tk"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            print("[Linux] tkinter 安装完成")
        else:
            print(f"[{PLATFORM_NAME}] 错误: 未找到 tkinter，请手动安装")
            sys.exit(1)


_ensure_dependencies()
_ensure_tkinter()

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

import requests
from bs4 import BeautifulSoup


# ============================================================
# 板块定义
# ============================================================

FORUM_SECTIONS = {
    "1": {"name": "亞洲無碼原創區", "fid": 2},
    "2": {"name": "亞洲有碼原創區", "fid": 15},
    "3": {"name": "歐美原創區",     "fid": 4},
    "4": {"name": "動漫原創區",     "fid": 5},
    "5": {"name": "國產原創區",     "fid": 25},
    "6": {"name": "中字原創區",     "fid": 26},
}


class Config:
    BASE_URL = "https://t66y.com"
    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "keep-alive",
    }
    COOKIE = ""
    PROXY = None
    MAGNET_DIR = "./magnets"
    RECORD_FILE = "./crawler_record.json"
    REQUEST_INTERVAL = (2, 5)
    MAX_RETRIES = 3
    TIMEOUT = 30
    ENCODING = "utf-8"


# ============================================================
# GUI 日志 Handler
# ============================================================

class QueueLogHandler(logging.Handler):
    """将日志输出到队列，供 GUI 线程安全读取"""

    def __init__(self, log_queue):
        super().__init__()
        self.log_queue = log_queue

    def emit(self, record):
        self.log_queue.put(self.format(record))


# ============================================================
# 爬虫核心（从原脚本移植，逻辑不变）
# ============================================================

class MagnetCrawler:

    MAGNET_PATTERN = re.compile(
        r'magnet:\?xt=urn:btih:[a-zA-Z0-9]{32,40}[^"\'<\s]*'
    )
    HASH_PATTERN = re.compile(r'(?<![a-fA-F0-9])([a-fA-F0-9]{40})(?![a-fA-F0-9])')
    RMDOWN_PATTERN = re.compile(
        r'https?://(?:www\.)?rmdown\.com/link\.php\?hash=\w+'
    )

    def __init__(self, config, logger, should_stop=None):
        self.config = config
        self.logger = logger
        self.should_stop = should_stop or (lambda: False)
        self.session = requests.Session()
        self.session.headers.update(config.HEADERS)
        if config.COOKIE:
            self.session.headers["Cookie"] = config.COOKIE
        if config.PROXY:
            self.session.proxies.update({
                "http": config.PROXY, "https": config.PROXY
            })
        os.makedirs(config.MAGNET_DIR, exist_ok=True)
        self.record = self._load_record()

    def _load_record(self):
        if os.path.exists(self.config.RECORD_FILE):
            try:
                with open(self.config.RECORD_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return {"crawled_threads": [], "magnet_links": []}

    def _save_record(self):
        with open(self.config.RECORD_FILE, "w", encoding="utf-8") as f:
            json.dump(self.record, f, ensure_ascii=False, indent=2)

    def _sleep(self):
        low, high = self.config.REQUEST_INTERVAL
        total = random.uniform(low, high)
        elapsed = 0
        while elapsed < total:
            if self.should_stop():
                return
            step = min(0.5, total - elapsed)
            time.sleep(step)
            elapsed += step

    def _request(self, url):
        for attempt in range(1, self.config.MAX_RETRIES + 1):
            try:
                resp = self.session.get(url, timeout=self.config.TIMEOUT)
                if self.config.ENCODING:
                    resp.encoding = self.config.ENCODING
                if resp.status_code == 200:
                    return resp
                self.logger.warning(f"HTTP {resp.status_code} on {url} (attempt {attempt})")
                if resp.status_code in (403, 404, 410):
                    break
            except requests.RequestException as e:
                self.logger.warning(f"请求异常 {url}: {e} (attempt {attempt})")
            if attempt < self.config.MAX_RETRIES:
                time.sleep(2 * attempt)
        return None

    def _parse_thread_list(self, html_text, min_downloads, days_back, include_cracked):
        soup = BeautifulSoup(html_text, "lxml")
        today = datetime.now()
        cutoff_date = today - timedelta(days=days_back - 1)
        cutoff_date = cutoff_date.replace(hour=0, minute=0, second=0, microsecond=0)

        threads = []
        all_tds = soup.find_all("td")
        tal_indices = [i for i, td in enumerate(all_tds) if "tal" in (td.get("class") or [])]

        for idx in tal_indices:
            td_title = all_tds[idx]
            a = td_title.find("a", href=True)
            if not a:
                continue
            href = a["href"]
            title = a.get_text(strip=True)
            thread_url = urljoin(self.config.BASE_URL, href)

            if not self._is_thread_url(thread_url):
                continue

            time_idx = idx + 1
            post_time_str = ""
            if time_idx < len(all_tds):
                time_td = all_tds[time_idx]
                span = time_td.find("span", class_="s3")
                if span:
                    post_time_str = span.get_text(strip=True)
                else:
                    post_time_str = time_td.get_text(strip=True)

            dl_idx = idx + 3
            download_count = 0
            if dl_idx < len(all_tds):
                dl_text = all_tds[dl_idx].get_text(strip=True)
                if dl_text and dl_text != "--":
                    try:
                        download_count = int(dl_text)
                    except ValueError:
                        download_count = 0

            post_date = self._parse_post_date(post_time_str, today)

            if post_date and post_date < cutoff_date:
                continue

            if download_count < min_downloads:
                continue

            if not include_cracked and ("破解" in title or "破坏" in title):
                continue

            threads.append({
                "url": thread_url,
                "title": title,
                "downloads": download_count,
                "date": post_date.strftime("%Y-%m-%d") if post_date else "unknown",
            })

        return threads

    def _is_thread_url(self, url):
        parsed = urlparse(url)
        path = parsed.path.lower()
        query = parse_qs(parsed.query)
        if re.match(r'.*/(?:thread\d+|post|forum)\.php$', path):
            return False
        if path.endswith(('/login.php', '/register.php', '/search.php',
                          '/hack.php', '/faq.php', '/profile.php',
                          '/notice.php', '/index.php')):
            return False
        if "htm_data" in path and path.endswith(('.html', '.htm')):
            return True
        if path.endswith('/read.php') and 'tid' in query:
            return True
        if re.search(r'/thread-\d+-\d+-\d+\.html?$', path):
            return True
        return False

    def _parse_post_date(self, time_str, today):
        if not time_str:
            return None
        time_str = time_str.strip()

        if "分鐘" in time_str or "分钟" in time_str or "小時" in time_str or "小时" in time_str:
            return today
        if "昨天" in time_str:
            return today - timedelta(days=1)
        if "前天" in time_str:
            return today - timedelta(days=2)

        m = re.search(r'(\d+)\s*天前', time_str)
        if m:
            return today - timedelta(days=int(m.group(1)))

        m = re.search(r'(\d+)\s*月前', time_str)
        if m:
            return today - timedelta(days=int(m.group(1)) * 30)

        m = re.search(r'(\d+)\s*年前', time_str)
        if m:
            return today - timedelta(days=int(m.group(1)) * 365)

        m = re.search(r'(\d+)\s*天$', time_str)
        if m:
            return today - timedelta(days=int(m.group(1)))

        m = re.search(r'(\d{1,2})-(\d{1,2})', time_str)
        if m:
            month, day = int(m.group(1)), int(m.group(2))
            year = today.year
            try:
                date = datetime(year, month, day)
                if date > today + timedelta(days=1):
                    date = date.replace(year=year - 1)
                return date
            except ValueError:
                pass

        m = re.search(r'(\d{4})-(\d{1,2})-(\d{1,2})', time_str)
        if m:
            try:
                return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                pass

        return None

    def _parse_thread_content(self, html_text, thread_url):
        soup = BeautifulSoup(html_text, "lxml")

        title_tag = soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else "unknown"

        for tag in soup(["script", "style", "nav", "header", "footer"]):
            tag.decompose()

        text = str(soup)
        magnets = []

        for m in self.MAGNET_PATTERN.findall(text):
            magnet = html.unescape(m)
            if magnet not in magnets:
                magnets.append(magnet)

        if not magnets:
            tpc = soup.find("div", class_="tpc_content")
            tpc_text = tpc.get_text(separator=" ", strip=True) if tpc else text

            tpc_clean = re.sub(r'https?://(?:www\.)?rmdown\.com/link\.php\?hash=\w+', '', tpc_text)

            hash_label = re.findall(
                r'(?:驗證編號|特征全码|特徵全碼|哈希值)[^a-fA-F0-9]*([a-fA-F0-9]{40})',
                tpc_clean, re.IGNORECASE
            )
            for h in hash_label:
                magnet = f"magnet:?xt=urn:btih:{h.upper()}"
                if magnet not in magnets:
                    magnets.append(magnet)

            if not magnets:
                rmdown_hashes = re.findall(
                    r'rmdown\.com/link\.php\?hash=(\w+)', text
                )
                for rh in rmdown_hashes:
                    if len(rh) >= 43 and rh.startswith('262'):
                        real_hash = rh[3:43]
                        if re.match(r'^[a-fA-F0-9]{40}$', real_hash):
                            magnet = f"magnet:?xt=urn:btih:{real_hash.upper()}"
                            if magnet not in magnets:
                                magnets.append(magnet)
                    elif re.match(r'^[a-fA-F0-9]{40}$', rh):
                        magnet = f"magnet:?xt=urn:btih:{rh.upper()}"
                        if magnet not in magnets:
                            magnets.append(magnet)

            if not magnets:
                all_hashes = self.HASH_PATTERN.findall(tpc_clean)
                for h in all_hashes:
                    magnet = f"magnet:?xt=urn:btih:{h.upper()}"
                    if magnet not in magnets:
                        magnets.append(magnet)

        magnets = magnets[:1]
        rmdown_links = list(set(self.RMDOWN_PATTERN.findall(text)))

        return {
            "url": thread_url,
            "title": title,
            "magnets": magnets,
            "rmdown_links": rmdown_links,
        }

    def crawl_forum(self, fid, section_name, max_pages, min_downloads, days_back, include_cracked=True):
        forum_url = f"{self.config.BASE_URL}/thread0806.php?fid={fid}"
        self.logger.info(f"开始爬取板块: {section_name} (fid={fid})")
        self.logger.info(f"过滤条件: 下载量>={min_downloads}, 最近{days_back}天, 最多{max_pages}页, 包含破解版={include_cracked}")

        total_magnets = 0
        total_threads = 0

        for page in range(1, max_pages + 1):
            if self.should_stop():
                self.logger.info("用户已停止爬取")
                break

            page_url = self._build_page_url(forum_url, page)
            self.logger.info(f"正在爬取第 {page}/{max_pages} 页")

            resp = self._request(page_url)
            if not resp:
                self.logger.warning(f"第 {page} 页获取失败")
                continue

            threads = self._parse_thread_list(
                resp.text, min_downloads, days_back, include_cracked
            )
            self.logger.info(f"第 {page} 页符合条件: {len(threads)} 个帖子")

            if not threads:
                self.logger.info(f"第 {page} 页无符合条件的帖子，停止爬取")
                break

            for thread in threads:
                if self.should_stop():
                    self.logger.info("用户已停止爬取")
                    break
                if thread["url"] in self.record["crawled_threads"]:
                    continue

                count = self._crawl_thread(thread, section_name)
                total_magnets += count
                total_threads += 1
                self._sleep()

            self._save_record()

            if self.should_stop():
                break

        self.logger.info(
            f"板块 {section_name} 完成: "
            f"爬取 {total_threads} 个帖子, "
            f"共 {total_magnets} 条磁力链接"
        )
        return total_magnets

    def _crawl_thread(self, thread_info, section_name):
        resp = self._request(thread_info["url"])
        if not resp:
            self.logger.warning(f"跳过（请求失败）: {thread_info['title'][:40]}")
            return 0

        data = self._parse_thread_content(resp.text, thread_info["url"])
        magnets = data["magnets"]
        rmdown_links = data.get("rmdown_links", [])

        self.logger.info(
            f"[{section_name}] {thread_info['title'][:45]} | "
            f"下载:{thread_info['downloads']} | "
            f"日期:{thread_info['date']} | "
            f"磁力:{len(magnets)}"
        )

        if magnets:
            self._save_magnets(magnets, thread_info, section_name, rmdown_links)
            self.record["magnet_links"].extend(magnets)
            self.record["crawled_threads"].append(thread_info["url"])
            self._save_record()
        else:
            self.logger.warning(f"未提取到磁力，下次会重试: {thread_info['title'][:40]}")

        return len(magnets)

    def _save_magnets(self, magnets, thread_info, section_name, rmdown_links=None):
        safe_name = re.sub(r'[\\/:*?"<>|]', '_', section_name)
        magnet_file = os.path.join(
            self.config.MAGNET_DIR, f"{safe_name}_magnets.txt"
        )
        with open(magnet_file, "a", encoding="utf-8") as f:
            f.write(f"# {thread_info['title']}\n")
            f.write(f"# 下载量: {thread_info['downloads']} | 日期: {thread_info['date']}\n")
            f.write(f"# URL: {thread_info['url']}\n")
            if rmdown_links:
                f.write(f"# rmdown下载链接: {', '.join(rmdown_links)}\n")
            for m in magnets:
                f.write(m + "\n")
            f.write("\n")

        pure_file = os.path.join(
            self.config.MAGNET_DIR, f"{safe_name}_pure_magnets.txt"
        )
        with open(pure_file, "a", encoding="utf-8") as f:
            for m in magnets:
                f.write(m + "\n")

    def _build_page_url(self, forum_url, page):
        if "?" in forum_url:
            if "page=" in forum_url:
                return re.sub(r'page=\d+', f'page={page}', forum_url)
            return f"{forum_url}&search=&page={page}"
        return f"{forum_url}?page={page}" if page > 1 else forum_url

    def export_magnets(self, section_name=None):
        magnets = sorted(set(self.record["magnet_links"]))
        if not magnets:
            self.logger.info("没有磁力链接可导出")
            return
        filename = "all_magnets.txt"
        if section_name:
            safe = re.sub(r'[\\/:*?"<>|]', '_', section_name)
            filename = f"{safe}_all_magnets.txt"
        output = os.path.join(self.config.MAGNET_DIR, filename)
        with open(output, "w", encoding="utf-8") as f:
            for m in magnets:
                f.write(m + "\n")
        self.logger.info(f"已导出 {len(magnets)} 条磁力链接到 {output}")


# ============================================================
# GUI 主窗口
# ============================================================

class CrawlerGUI:

    def __init__(self, root):
        self.root = root
        self.root.title(f"论坛磁力链接爬虫 ({PLATFORM_NAME})")
        self.root.geometry("700x680")
        self.root.minsize(600, 580)

        self.log_queue = queue.Queue()
        self.crawler_thread = None
        self.is_running = False

        self._setup_logger()
        self._build_ui()
        self._poll_log_queue()

    def _setup_logger(self):
        self.logger = logging.getLogger("MagnetCrawlerGUI")
        self.logger.setLevel(logging.INFO)
        self.logger.handlers.clear()
        handler = QueueLogHandler(self.log_queue)
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%H:%M:%S"))
        self.logger.addHandler(handler)

    def _build_ui(self):
        # ---- 参数区 ----
        param_frame = ttk.LabelFrame(self.root, text="爬取参数", padding=12)
        param_frame.pack(fill=tk.X, padx=10, pady=(10, 5))

        # 板块选择
        ttk.Label(param_frame, text="板块:").grid(row=0, column=0, sticky=tk.W, pady=4)
        self.forum_var = tk.StringVar(value="亞洲有碼原創區")
        forum_names = [info["name"] for info in FORUM_SECTIONS.values()] + ["全部板块"]
        ttk.OptionMenu(param_frame, self.forum_var, "亞洲有碼原創區", *forum_names).grid(
            row=0, column=1, sticky=tk.EW, pady=4, padx=(5, 0)
        )

        # 最低下载量
        ttk.Label(param_frame, text="最低下载量:").grid(row=1, column=0, sticky=tk.W, pady=4)
        self.dl_var = tk.StringVar(value="50")
        ttk.Entry(param_frame, textvariable=self.dl_var, width=15).grid(
            row=1, column=1, sticky=tk.W, pady=4, padx=(5, 0)
        )
        ttk.Label(param_frame, text="(0=不限, --的帖子视为0)", foreground="gray").grid(
            row=1, column=2, sticky=tk.W, pady=4, padx=(5, 0)
        )

        # 爬取方式
        ttk.Label(param_frame, text="爬取方式:").grid(row=2, column=0, sticky=tk.W, pady=4)
        self.mode_var = tk.StringVar(value="pages")
        mode_frame = ttk.Frame(param_frame)
        mode_frame.grid(row=2, column=1, columnspan=2, sticky=tk.W, pady=4, padx=(5, 0))
        ttk.Radiobutton(mode_frame, text="按页数", variable=self.mode_var, value="pages",
                        command=self._on_mode_change).pack(side=tk.LEFT)
        ttk.Radiobutton(mode_frame, text="按天数", variable=self.mode_var, value="days",
                        command=self._on_mode_change).pack(side=tk.LEFT, padx=(10, 0))

        # 页数/天数输入
        self.count_label = ttk.Label(param_frame, text="爬取页数:")
        self.count_label.grid(row=3, column=0, sticky=tk.W, pady=4)
        self.count_var = tk.StringVar(value="5")
        ttk.Entry(param_frame, textvariable=self.count_var, width=15).grid(
            row=3, column=1, sticky=tk.W, pady=4, padx=(5, 0)
        )

        # 破解版
        ttk.Label(param_frame, text="破解版:").grid(row=4, column=0, sticky=tk.W, pady=4)
        self.crack_var = tk.StringVar(value="exclude")
        crack_frame = ttk.Frame(param_frame)
        crack_frame.grid(row=4, column=1, columnspan=2, sticky=tk.W, pady=4, padx=(5, 0))
        ttk.Radiobutton(crack_frame, text="排除破解版", variable=self.crack_var, value="exclude").pack(side=tk.LEFT)
        ttk.Radiobutton(crack_frame, text="包含破解版", variable=self.crack_var, value="include").pack(side=tk.LEFT, padx=(10, 0))

        # 高级选项
        adv_frame = ttk.LabelFrame(self.root, text="高级选项（可选）", padding=8)
        adv_frame.pack(fill=tk.X, padx=10, pady=(0, 5))

        ttk.Label(adv_frame, text="代理:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.proxy_var = tk.StringVar()
        ttk.Entry(adv_frame, textvariable=self.proxy_var, width=30).grid(row=0, column=1, sticky=tk.W, pady=2, padx=(5, 0))
        ttk.Label(adv_frame, text="Cookie:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.cookie_var = tk.StringVar()
        ttk.Entry(adv_frame, textvariable=self.cookie_var, width=45).grid(row=1, column=1, sticky=tk.EW, pady=2, padx=(5, 0))
        adv_frame.columnconfigure(1, weight=1)

        # ---- 按钮 ----
        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill=tk.X, padx=10, pady=5)

        self.start_btn = ttk.Button(btn_frame, text="开始爬取", command=self._start_crawl)
        self.start_btn.pack(side=tk.LEFT)

        self.stop_btn = ttk.Button(btn_frame, text="停止", command=self._stop_crawl, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=(8, 0))

        self.clear_btn = ttk.Button(btn_frame, text="清空日志", command=self._clear_log)
        self.clear_btn.pack(side=tk.LEFT, padx=(8, 0))

        ttk.Separator(btn_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)

        ttk.Button(btn_frame, text="打开项目目录", command=self._open_project_dir).pack(side=tk.LEFT)
        ttk.Button(btn_frame, text="打开 magnets", command=self._open_magnets_dir).pack(side=tk.LEFT, padx=(8, 0))

        ttk.Separator(btn_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)

        self.clear_cache_btn = ttk.Button(btn_frame, text="清除缓存", command=self._clear_cache)
        self.clear_cache_btn.pack(side=tk.LEFT)
        help_label = ttk.Label(btn_frame, text=" ?", foreground="gray", cursor="question_arrow")
        help_label.pack(side=tk.LEFT)
        self._create_tooltip(help_label, "清除爬取记录文件 (crawler_record.json)\n\n"
                                         "点击后删除断点续爬记录，下次运行时会从头开始爬取所有帖子\n"
                                         "已保存的磁力链接文件不会受影响")

        # ---- 进度条 ----
        self.progress = ttk.Progressbar(self.root, mode="indeterminate")
        self.progress.pack(fill=tk.X, padx=10, pady=(0, 5))

        # ---- 日志区 ----
        ttk.Label(self.root, text="运行日志:").pack(anchor=tk.W, padx=10)
        self.log_text = scrolledtext.ScrolledText(self.root, height=18, wrap=tk.WORD, font=(MONO_FONT, 9))
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=(2, 10))
        self.log_text.tag_configure("red", foreground="red")
        self.log_text.configure(state=tk.DISABLED)

        param_frame.columnconfigure(1, weight=1)

    def _on_mode_change(self):
        if self.mode_var.get() == "pages":
            self.count_label.config(text="爬取页数:")
            self.count_var.set("5")
        else:
            self.count_label.config(text="爬取天数:")
            self.count_var.set("2")

    def _validate_inputs(self):
        try:
            min_dl = int(self.dl_var.get())
        except ValueError:
            messagebox.showerror("错误", "最低下载量必须是数字")
            return None

        try:
            count = int(self.count_var.get())
            if count < 1:
                messagebox.showerror("错误", "页数/天数至少为 1")
                return None
        except ValueError:
            messagebox.showerror("错误", "页数/天数必须是数字")
            return None

        return min_dl, count

    def _start_crawl(self):
        result = self._validate_inputs()
        if not result:
            return

        min_dl, count = result
        forum_name = self.forum_var.get()
        include_cracked = (self.crack_var.get() == "include")

        if self.mode_var.get() == "pages":
            max_pages = count
            days_back = 9999
        else:
            max_pages = 9999
            days_back = count

        config = Config()
        if self.proxy_var.get().strip():
            config.PROXY = self.proxy_var.get().strip()
        if self.cookie_var.get().strip():
            config.COOKIE = self.cookie_var.get().strip()

        self.is_running = True
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.progress.start(10)

        self.crawler_thread = threading.Thread(
            target=self._run_crawl,
            args=(config, forum_name, min_dl, max_pages, days_back, include_cracked),
            daemon=True
        )
        self.crawler_thread.start()

    def _run_crawl(self, config, forum_name, min_dl, max_pages, days_back, include_cracked):
        try:
            crawler = MagnetCrawler(config, self.logger, should_stop=lambda: not self.is_running)

            if forum_name == "全部板块":
                for info in FORUM_SECTIONS.values():
                    if not self.is_running:
                        self.logger.info("用户已停止爬取")
                        break
                    crawler.crawl_forum(
                        info["fid"], info["name"],
                        max_pages, min_dl, days_back, include_cracked
                    )
                    crawler.export_magnets(info["name"])
            else:
                fid = None
                for info in FORUM_SECTIONS.values():
                    if info["name"] == forum_name:
                        fid = info["fid"]
                        break
                if fid is None:
                    self.logger.error(f"未找到板块: {forum_name}")
                    return

                crawler.crawl_forum(
                    fid, forum_name,
                    max_pages, min_dl, days_back, include_cracked
                )
                crawler.export_magnets(forum_name)

            self.logger.info("=" * 50)
            self.logger.info("全部完成")
            self.log_queue.put(f"[RED]磁力文件保存在: {os.path.abspath(config.MAGNET_DIR)}[/RED]")
        except Exception as e:
            self.logger.error(f"运行异常: {e}")
        finally:
            self.root.after(0, self._on_crawl_done)

    def _on_crawl_done(self):
        self.is_running = False
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.progress.stop()

    def _stop_crawl(self):
        self.is_running = False
        self.logger.info("正在停止... (当前帖子完成后停止)")

    def _poll_log_queue(self):
        while not self.log_queue.empty():
            try:
                msg = self.log_queue.get_nowait()
                self.log_text.configure(state=tk.NORMAL)
                if msg.startswith("[RED]") and msg.endswith("[/RED]"):
                    text = msg[5:-6]
                    self.log_text.insert(tk.END, text + "\n", "red")
                else:
                    self.log_text.insert(tk.END, msg + "\n")
                self.log_text.see(tk.END)
                self.log_text.configure(state=tk.DISABLED)
            except queue.Empty:
                break
        self.root.after(100, self._poll_log_queue)

    def _clear_log(self):
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _open_project_dir(self):
        path = os.path.abspath(".")
        self._open_folder(path)

    def _open_magnets_dir(self):
        path = os.path.abspath(Config.MAGNET_DIR)
        os.makedirs(path, exist_ok=True)
        self._open_folder(path)

    def _open_folder(self, path):
        try:
            if sys.platform == "win32":
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception as e:
            messagebox.showerror("错误", f"无法打开文件夹: {e}")

    def _clear_cache(self):
        record_path = os.path.abspath(Config.RECORD_FILE)
        if not os.path.exists(record_path):
            messagebox.showinfo("提示", "缓存文件不存在，无需清除")
            return
        if messagebox.askyesno("确认", f"确定要删除爬取记录吗？\n\n{record_path}\n\n"
                                        "删除断点续爬记录后，下次运行会从头爬取所有帖子。\n"
                                        "已保存的磁力链接不受影响。"):
            try:
                os.remove(record_path)
                self.logger.info(f"已删除缓存文件: {record_path}")
                messagebox.showinfo("成功", "缓存已清除")
            except Exception as e:
                messagebox.showerror("错误", f"删除失败: {e}")

    def _create_tooltip(self, widget, text):
        """给 widget 绑定悬浮提示"""
        tooltip = None

        def show_tip(event):
            nonlocal tooltip
            if tooltip is not None:
                return
            x = widget.winfo_rootx() + 20
            y = widget.winfo_rooty() + widget.winfo_height() + 5
            tooltip = tk.Toplevel(widget)
            tooltip.wm_overrideredirect(True)
            tooltip.wm_geometry(f"+{x}+{y}")
            label = tk.Label(tooltip, text=text, justify=tk.LEFT,
                            background="#ffffe0", relief=tk.SOLID, borderwidth=1,
                            font=(CJK_FONT, 9), padx=8, pady=5)
            label.pack()

        def hide_tip(event):
            nonlocal tooltip
            if tooltip is not None:
                tooltip.destroy()
                tooltip = None

        widget.bind("<Enter>", show_tip)
        widget.bind("<Leave>", hide_tip)


# ============================================================
# 主入口
# ============================================================

def main():
    root = tk.Tk()
    app = CrawlerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
