"""保存 UI Moments 仓库位置并按需启动本地预览。"""

import argparse
from functools import partial
from http.client import HTTPConnection, HTTPException
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
import subprocess
import sys
import time


HOST = "127.0.0.1"
PORTS = range(5173, 5177)
JAVASCRIPT_TYPES = {"text/javascript", "application/javascript"}


class GalleryHandler(SimpleHTTPRequestHandler):
    # 部分系统会将 .mjs 识别成纯文本，导致浏览器拒绝执行。
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".mjs": "text/javascript"}


def config_path():
    variable = "LOCALAPPDATA" if os.name == "nt" else "XDG_CONFIG_HOME"
    directory = Path(os.environ.get(variable) or Path.home() / ".config")
    return directory / "ui-moments-skill" / "repository.txt"


def validate_repo(path):
    repo = path.expanduser().resolve()
    for entry in ("assets/catalog.mjs", "gallery/works.js", "tools/package-site.mjs"):
        if not (repo / entry).is_file():
            raise ValueError("指定位置缺少 UI Moments 仓库文件，请提供仓库根目录。")
    return repo


def saved_repo():
    path = config_path()
    if not path.is_file():
        raise ValueError("尚未配置 UI Moments 仓库位置，请询问用户。")
    location = path.read_text(encoding="utf-8").strip()
    if not location:
        raise ValueError("已保存的仓库位置为空，请询问用户。")
    return validate_repo(Path(location))


def serves_gallery(port, homepage, module_path):
    connection = HTTPConnection(HOST, port, timeout=0.5)
    try:
        connection.request("GET", "/")
        response = connection.getresponse()
        if response.status != 200 or response.read(len(homepage) + 1) != homepage:
            return False
        connection.request("HEAD", module_path)
        response = connection.getresponse()
        content_type = response.getheader("Content-Type", "").split(";", 1)[0].strip()
        return response.status == 200 and content_type in JAVASCRIPT_TYPES
    except (OSError, HTTPException):
        return False
    finally:
        connection.close()


def start_gallery(site):
    if not (site / "index.html").is_file():
        raise ValueError("缺少 _site/index.html，请按仓库 README 构建并打包。")
    homepage = (site / "index.html").read_bytes()
    module = re.search(rb'<script\b[^>]*\bsrc="(?:\./)?(assets/[^"]+\.mjs)"', homepage)
    if module is None:
        raise ValueError("站点产物缺少预览脚本，请重新构建并打包。")
    module_path = "/" + module[1].decode("ascii")

    for port in PORTS:
        if serves_gallery(port, homepage, module_path):
            return port

    if os.name == "nt":
        detach = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
    else:
        detach = {"start_new_session": True}
    for port in PORTS:
        process = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "serve", str(site), str(port)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **detach,
        )
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if serves_gallery(port, homepage, module_path):
                return port
            if process.poll() is not None:
                break
            time.sleep(0.1)
        if process.poll() is None:
            process.terminate()
            process.wait()

    raise ValueError("无法启动预览，已尝试端口 5173、5174、5175、5176。请检查端口占用或 Python 权限。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("repo", help="查看已配置的仓库")
    configure = commands.add_parser("set-repo", help="校验并保存仓库位置")
    configure.add_argument("path", type=Path)
    commands.add_parser("start", help="启动或复用本地预览")
    serve = commands.add_parser("serve", help="在前台运行预览服务")
    serve.add_argument("site", type=Path)
    serve.add_argument("port", type=int)
    args = parser.parse_args()

    try:
        if args.command == "repo":
            print(saved_repo())
        elif args.command == "set-repo":
            repo = validate_repo(args.path)
            path = config_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(str(repo) + "\n", encoding="utf-8")
        elif args.command == "start":
            port = start_gallery(saved_repo() / "_site")
            print(f"http://{HOST}:{port}/")
        else:
            handler = partial(GalleryHandler, directory=args.site)
            with ThreadingHTTPServer((HOST, args.port), handler) as server:
                server.serve_forever()
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
