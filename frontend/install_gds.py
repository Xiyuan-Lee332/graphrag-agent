# -*- coding: utf-8 -*-
"""一键安装 Neo4j GDS 插件。
双击 一键安装GDS插件.bat 运行。自动：查版本 → 找Neo4j目录 → 下载匹配的GDS → 配置。"""
import os
import glob
import time
import shutil
import urllib.request

NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_USER = os.environ.get("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "12345678")

# GDS 最新补丁版本
GDS_PATCH = {
    "2.13": "2.13.4", "2.12": "2.12.0", "2.11": "2.11.0", "2.10": "2.10.1",
    "2.9": "2.9.0", "2.8": "2.8.0", "2.7": "2.7.0", "2.6": "2.6.8",
    "2.5": "2.5.7", "2.4": "2.4.6", "2.3": "2.3.4", "2.2": "2.2.7",
    "2.1": "2.1.13", "2.0": "2.0.5", "2.14": "2.14.0", "2.15": "2.15.0",
    "2.16": "2.16.0", "2.17": "2.17.0", "2.18": "2.18.0", "2.19": "2.19.0",
    "2.20": "2.20.0", "2.21": "2.21.0", "2.22": "2.22.0", "2.23": "2.23.0",
    "2.24": "2.24.0", "2.25": "2.25.0", "2.26": "2.26.0", "2.27": "2.27.0",
}
# Neo4j 5.x -> GDS 版本（来自官方兼容矩阵）
NEO4J5_TO_GDS = {
    "5.26": "2.13", "5.25": "2.12", "5.24": "2.12", "5.23": "2.11",
    "5.22": "2.10", "5.21": "2.9", "5.20": "2.9", "5.19": "2.9",
    "5.18": "2.9", "5.17": "2.9", "5.16": "2.8", "5.15": "2.7",
    "5.14": "2.6", "5.13": "2.6", "5.12": "2.6", "5.11": "2.6",
    "5.10": "2.5", "5.9": "2.5", "5.8": "2.5", "5.7": "2.5", "5.6": "2.5",
    "5.5": "2.4", "5.4": "2.3", "5.3": "2.2", "5.2": "2.1", "5.1": "2.1",
    "5.0": "2.0",
}
NEO4J_2025_TO_GDS = {1: "2.14", 2: "2.15", 3: "2.16", 4: "2.17", 5: "2.18",
                     6: "2.19", 7: "2.20", 8: "2.21", 9: "2.22", 10: "2.23",
                     11: "2.24", 12: "2.25"}

DRIVE_HINTS = ["C:", "D:", "E:", "F:"]


def get_neo4j_version():
    from neo4j import GraphDatabase
    drv = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    try:
        with drv.session() as s:
            rec = s.run("CALL dbms.components() YIELD name, versions, edition "
                        "WHERE name = 'Neo4j Kernel' RETURN versions[0] AS v, edition").single()
            return rec["v"], rec["edition"]
    finally:
        drv.close()


def gds_already_installed():
    from neo4j import GraphDatabase
    drv = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    try:
        with drv.session() as s:
            s.run("RETURN 1").single()
            try:
                s.run("CALL gds.version() YIELD version RETURN version").single()
                return True
            except Exception:
                return False
    finally:
        drv.close()


def pick_gds(version):
    parts = version.split(".")
    if parts[0] == "5":
        gds = NEO4J5_TO_GDS.get("5." + parts[1])
        return GDS_PATCH.get(gds) if gds else None
    if parts[0] == "4" and parts[1] == "4":
        return "2.6.8"  # 4.4.9+
    if parts[0] == "2025":
        gds = NEO4J_2025_TO_GDS.get(int(parts[1]))
        return GDS_PATCH.get(gds) if gds else None
    if parts[0] == "2026":
        m = int(parts[1])
        return "2026.%02d.0" % m
    return None


def find_neo4j_home(version):
    """按 lib/neo4j-<版本>.jar 和 conf/neo4j.conf 定位安装目录"""
    print("  正在搜索 Neo4j 安装目录（可能要几十秒）...")
    marker = "neo4j-%s.jar" % version
    candidates = []
    for drive in DRIVE_HINTS:
        if not os.path.exists(drive + "\\"):
            continue
        for pattern in (
            drive + "\\*neo4j*\\",
            drive + "\\Program Files\\*neo4j*\\",
            drive + "\\Program Files\\Neo4j*\\",
            drive + "\\soft*\\*neo4j*\\",
            drive + "\\tools\\*neo4j*\\",
        ):
            candidates += glob.glob(pattern)
    # Neo4j Desktop
    desktop = os.path.join(os.path.expanduser("~"), ".Neo4jDesktop", "relate-data", "dbmss", "dbms-*")
    candidates += glob.glob(desktop)
    for cand in candidates:
        if os.path.exists(os.path.join(cand, "conf", "neo4j.conf")) and \
           os.path.exists(os.path.join(cand, "lib", marker)):
            return cand
    return None


def download_jar(tag, dest):
    url = "https://github.com/neo4j/graph-data-science/releases/download/%s/neo4j-graph-data-science-%s.jar" % (tag, tag)
    mirrors = [
        url,
        "https://mirror.ghproxy.com/" + url,
        "https://ghfast.top/" + url,
    ]
    for i, u in enumerate(mirrors, 1):
        try:
            print("  下载源 %d/%d ..." % (i, len(mirrors)))
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as resp, open(dest, "wb") as f:
                total = int(resp.headers.get("Content-Length") or 0)
                got = 0
                last = time.time()
                while True:
                    chunk = resp.read(1024 * 256)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    if time.time() - last > 2:
                        last = time.time()
                        if total:
                            print("  已下载 %.1f / %.1f MB (%d%%)" % (got / 1e6, total / 1e6, got * 100 // total), flush=True)
            if got < 10_000_000:
                raise RuntimeError("文件太小，可能不完整")
            return True
        except Exception as e:
            print("  ✗ 该下载源失败:", e)
            try:
                os.remove(dest)
            except OSError:
                pass
    return False


def patch_conf(home):
    conf = os.path.join(home, "conf", "neo4j.conf")
    with open(conf, "r", encoding="utf-8") as f:
        lines = f.readlines()
    need = True
    for ln in lines:
        s = ln.strip()
        if s.startswith("dbms.security.procedures.unrestricted") and "gds" in s:
            need = False
    if need:
        with open(conf, "a", encoding="utf-8") as f:
            f.write("\ndbms.security.procedures.unrestricted=gds.*\n")
        print("  ✅ 已在 neo4j.conf 添加 GDS 权限配置")
    else:
        print("  ✅ neo4j.conf 已有 GDS 配置")


def main():
    print("=" * 46)
    print("  一键安装 Neo4j GDS 插件")
    print("=" * 46)
    print("\n[1/5] 连接 Neo4j ...")
    try:
        version, edition = get_neo4j_version()
    except Exception as e:
        print("  ✗ 连不上 Neo4j（%s）" % e)
        print("  请先确认 Neo4j 已经启动，再重新运行本工具。")
        return
    print("  ✅ Neo4j 版本:", version, "| 版本类型:", edition)

    print("\n[2/5] 检查 GDS 是否已装 ...")
    if gds_already_installed():
        print("  ✅ GDS 其实已经装好了！问题出在别处，请把之前的报错截屏发给助手。")
        return

    print("\n[3/5] 选择匹配的 GDS 版本 ...")
    tag = pick_gds(version)
    if not tag:
        print("  ✗ 不认识这个 Neo4j 版本：%s，请截屏发给助手。" % version)
        return
    print("  ✅ 将安装 GDS", tag)

    print("\n[4/5] 定位 Neo4j 安装目录 ...")
    home = find_neo4j_home(version)
    if not home:
        print("  ✗ 没找到 Neo4j 安装目录。请截屏发给助手，并告诉我 Neo4j 装在哪里。")
        return
    print("  ✅ 找到:", home)

    print("\n[5/5] 下载并安装 GDS（约 60MB，请耐心等）...")
    jar = "neo4j-graph-data-science-%s.jar" % tag
    tmp = os.path.join(os.environ.get("TEMP", "."), jar)
    if not download_jar(tag, tmp):
        print("  ✗ 下载失败。请截屏发给助手。")
        return
    plugins = os.path.join(home, "plugins")
    os.makedirs(plugins, exist_ok=True)
    shutil.copy(tmp, os.path.join(plugins, jar))
    print("  ✅ 已放入 plugins 文件夹")
    patch_conf(home)
    print("\n" + "=" * 46)
    print("🎉 安装完成！还差最后一步：")
    print("  1. 重启 Neo4j：")
    print("     - 如果是 Desktop：在 Desktop 里点 Restart")
    print("     - 如果是命令行启动的：先 Ctrl+C 停掉，再重新启动")
    print("  2. 重新运行建库命令：")
    print("     python graphrag_agent\\integrations\\build\\main.py")
    print("=" * 46)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n已取消。")
    input("\n按回车键关闭窗口...")
