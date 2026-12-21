"""Reborn Texture Edition. Local-only overlay for MHGURecomp Enhanced 0.5.0."""
import argparse
import shutil
import zipfile
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "PlayerData"
HOME = STATE / "home"
CONFIG = STATE / "client.json"
MODS = STATE / "mods"
CODEC = "https://raw.githubusercontent.com/Scrimas/MHGU-Definitive-Edition/5c5f062e2af1179fe035c75f4620011c1f82cdb8/tools/tex.py"
SHA = "91a5532591832f6b756b02f0db23ea2ac7e80a85d39879928dac1d51eaf50b78"
BINS = {"mhgurecomp.exe":"d740395db8ba742e9241179d8579a143dc5abcfdb82825fefa82e363e60435b4",
        "mhgugame.dll":"b8bbbd11f893bbe7ad142310035b1ce5b3f2d0d10ca8c7d34ce1b5b3574ae21d"}
sys.path[:0] = [str(ROOT/"tools"), str(ROOT/"player")]
import partial_arc as arc
from texture import _upscale_sharpen


def codec():
    file = STATE / "vendor/tex.py"
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(CODEC, timeout=45) as response:
            data = response.read(2_000_000)
        if hashlib.sha256(data).hexdigest()!= SHA:
            raise ValueError("TEX 下载校验失败")
        file.write_bytes(data)
    if hashlib.sha256(file.read_bytes()).hexdigest()!= SHA:
        raise ValueError("TEX 文件校验失败")
    spec = importlib.util.spec_from_file_location("tex",file)
    tex = importlib.util.module_from_spec(spec)
    sys.modules["tex"] = tex
    spec.loader.exec_module(tex)
    return tex


def targets():
    yield "enemy/em080_00.arc", ["em080_00_BM","em080_00_heat_BM"]
    yield "weapon/w00/181.arc", ["two181_BM"]
    for slot in ("helm","body","arm","wst","leg"):
        yield f"player/com/m/741/{slot}.arc", [f"m_{slot}741_BM"]
    for area in ("02","06"):
        yield f"stage/m01d/a{area}.arc", ["m01a02d-wall04_BM"] if area=="02" else ["m01a06d-tree02_BM"]


def build(data):
    tex = codec()
    with tempfile.TemporaryDirectory(dir=STATE) as tmp:
        tmp=Path(tmp)
        digest=hashlib.sha256()
        report={}
        for path, names in targets():
            print("处理",path,flush=True)
            entries=arc.read(data/"romfs/nativeNX/arc"/path)
            patch={}
            for key,raw in entries.items():
                leaf=key[0].split("\\")[-1]
                if key[1]!=0x241f5deb or leaf not in names:
                    continue
                h=tex.parse(raw)
                if h["fmt"]!=0x17 or h["faces"]!=1 or max(h["width"],h["height"])>1024:
                    raise ValueError("非预期纹理格式 "+leaf)
                patch[key]=_upscale_sharpen(raw)
            if len(patch)!=len(names):
                raise ValueError("条目不匹配 "+path)
            report[path]=arc.verify(entries,patch)
            dest=tmp/"arc"/path
            arc.write(dest,patch)
            digest.update(path.encode())
            digest.update(dest.read_bytes())
        name="Reborn-"+digest.hexdigest()[:16]
        folder=MODS/name
        relative=Path("romfs/nativeNX/partial")/name/"arc"
        if folder.exists():
            for path in report:
                if (folder/relative/path).read_bytes()!=(tmp/"arc"/path).read_bytes():
                    raise ValueError("已安装文件与生成结果不一致")
        else:
            ready=tmp/name
            (ready/relative).parent.mkdir(parents=True)
            (tmp/"arc").rename(ready/relative)
            ready.rename(folder)
        (MODS/"load_order.txt").write_text(name+"\n",encoding="utf8")
        print("本地生成完成",name,sum(report.values()),"textures")
        return name, report


def environment(client,data,quick=False,stock=False):
    for d in ("save","backup","tmp","cache","local","roaming","empty","shots","bonus","engine_modules"):
        (HOME/d).mkdir(parents=True,exist_ok=True)
    env={k:v for k,v in os.environ.items() if not k.upper().startswith("MHGU_")}
    env.update(MHGU_GAME_DIR=str(data),MHGU_HOME=str(HOME),MHGU_GAME_LIB=str(client/"mhgugame.dll"),
               MHGU_CONFIG=str(HOME/"mhgurecomp.ini"), MHGU_SAVE_DIR=str(HOME/"save"),
               MHGU_BACKUP_DIR=str(HOME/"backup"),MHGU_MODS_DIR=str(HOME/"empty" if stock else MODS),
               MHGU_ENGINE_MODULES_DIR=str(HOME/"engine_modules"),MHGU_BONUS_DIR=str(HOME/"bonus"),
               MHGU_PIPELIST=str(client/"pipelines.list"),MHGU_NO_LAUNCHER="1",
               LOCALAPPDATA=str(HOME/"local"),APPDATA=str(HOME/"roaming"),TEMP=str(HOME/"tmp"),TMP=str(HOME/"tmp"))
    if quick:
        if not (HOME/"save/save_0/system").is_file():
            raise ValueError("请先正常创建首个角色并在村庄存档。")
        env.update(MHGU_QUICKHUNT="601",MHGU_START_AREA="2")
    return env


def check_client(client,data):
    for name,sha in BINS.items():
        if hashlib.sha256((client/name).read_bytes()).hexdigest()!=sha:
            raise ValueError("请选择上游原版 Enhanced 0.5.0 文件夹，版本不匹配："+name)
    for item in ("exefs/main","exefs/sdk","romfs/nativeNX/arc/enemy/em080_00.arc"):
        if not (data/item).is_file():
            raise ValueError("游戏数据不完整，缺少 "+item)


def install(client,data):
    check_client(client,data)
    MODS.mkdir(exist_ok=True,parents=True)
    env=environment(client,data)
    exe=str(client/"mhgurecomp.exe")
    for flag in ("--check-gamelib","--check-rom"):
        subprocess.run([exe,flag],cwd=HOME,env=env,check=True)
    name,report=build(data)
    temp=CONFIG.with_suffix(".tmp")
    temp.write_text(json.dumps(dict(client=str(client),data=str(data),name=name,entries=report),indent=2),encoding="utf8")
    temp.replace(CONFIG)


def launch(quick=False,stock=False):
    config=json.loads(CONFIG.read_text(encoding="utf8"))
    client,data=Path(config["client"]),Path(config["data"])
    if not stock and not (MODS/config["name"]).is_dir():
        raise ValueError("补丁目录不存在，请重新安装。")
    env=environment(client,data,quick,stock)
    print("运行中。请在游戏窗口正常退出，勿关闭此窗口。",flush=True)
    with (STATE/"play.log").open("ab") as log:
        subprocess.run([str(client/"mhgurecomp.exe")],cwd=HOME,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)


RUNTIME = "https://github.com/dzxrly/MHGURecomp-Enhanced/releases/download/0.5.0/MHGURecomp-Enhancement-win_x86-64.zip"
ZIP_SHA = "5bedd9165dc1794783a21db32488627f8adc69d80992871c1870a3e1b5d44915"


def runtime():
    folder = STATE / "Windows-MHGURecomp"
    if folder.is_dir():
        return folder
    archive = STATE / RUNTIME.split("/")[-1]
    with tempfile.TemporaryDirectory(dir=STATE) as directory:
        tmp = Path(directory)
        if not archive.exists():
            print("正在从上游下载 Enhanced 0.5.0（约 709 MB），请等待。", flush=True)
            with urllib.request.urlopen(RUNTIME, timeout=90) as response, (tmp/"download").open("wb") as out:
                shutil.copyfileobj(response, out)
            archive = tmp / "download"
        digest = hashlib.sha256()
        with archive.open("rb") as stream:
            for block in iter(lambda: stream.read(1048576), b""):
                digest.update(block)
        if digest.hexdigest() != ZIP_SHA:
            raise ValueError("客户端压缩包校验失败，请参照教程重新下载。")
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)
        (tmp/folder.name).rename(folder)
    return folder


def setup():
    print("请将含有 exefs 和 romfs 的游戏数据文件夹拖入此窗口，按回车。")
    path = input("> ").strip().strip('"')
    if not path:
        raise ValueError("未选择文件夹")
    data = Path(path).resolve()
    if not all((data/x).is_file() for x in ("exefs/main","exefs/sdk","romfs/nativeNX/arc/enemy/em080_00.arc")):
        raise ValueError("请选择包含 exefs 和 romfs 的上一级文件夹。")
    install(runtime(), data)


def main():
    import msvcrt
    ap=argparse.ArgumentParser()
    ap.add_argument("--install",type=Path)
    ap.add_argument("--data",type=Path)
    ap.add_argument("--tiger",action="store_true")
    ap.add_argument("--forest",action="store_true")
    ap.add_argument("--forest601",action="store_true")
    ap.add_argument("--setup",action="store_true")
    ap.add_argument("--quick",action="store_true")
    ap.add_argument("--stock",action="store_true")
    a=ap.parse_args()
    STATE.mkdir(exist_ok=True)
    with (STATE/"session.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        if a.tiger:
            import tiger
            tiger.main()
            return
        if a.forest or a.forest601:
            import forest
            forest.main(a.forest601)
            return
        if a.install:
            client=a.install.resolve()
            install(client,(a.data or client/"data").resolve())
        else:
            if a.setup or not CONFIG.is_file():
                setup()
            if not a.setup:
                if a.quick:
                    print("仅限第一栏角色已在村庄存档。集会所可能导致崩溃，其他情况请关闭窗口。")
                    if input("已在村庄存档请输入 Y 并回车 > ").strip().lower() != "y":
                        return
                launch(a.quick,a.stock)


if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print("未完成。请检查版本、目录、网络和是否已有游戏运行。",exc)
        sys.exit(1)
