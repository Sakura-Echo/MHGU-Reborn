"""Local Forest Light V4.1 builder. Never distribute the input or output art."""
from pathlib import Path
import hashlib, json, os, shutil, subprocess, sys, tempfile, urllib.request
import play

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE/'forest.profile').read_bytes())
DEST = play.STATE/'Forest601'
TOOLS = {'mod.py':'e63c560ae8a9c42eb4a396d402a5e253185ddb8f2c752f52fd61d4102e229dd8',
         'arcpack.py':'2d28ca12423972a0ef84b2ced82fdba27702859242c0a23cc9c9aef9d0bc32d6'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bake(data, layers, dest):
    play.codec()
    vendor = play.STATE/'vendor'
    for name, expected in TOOLS.items():
        path = vendor/name
        if not path.exists():
            with urllib.request.urlopen(play.CODEC.rsplit('/',1)[0]+'/'+name,timeout=60) as response:
                content = response.read(2000000)
            if hashlib.sha256(content).hexdigest()!=expected:
                raise ValueError(name+' 上游文件校验失败')
            path.write_bytes(content)
        if sha(path)!=expected:
            raise ValueError(name+' 本地工具校验失败')
        spec = play.importlib.util.spec_from_file_location(path.stem,path)
        module = play.importlib.util.module_from_spec(spec)
        sys.modules[path.stem] = module
        spec.loader.exec_module(module)
    import rt_scene, materials
    layer = SPEC['layers'][2]
    for job in (rt_scene,materials):
        job.STAGE = layers/layer/'romfs/nativeNX/partial'/layer/'arc/stage/m01d/a02.arc'
        job.ORIGINAL = data/'romfs/nativeNX/arc/stage/m01d/a02.arc'
        job.OUT = dest
        print('生成',job.__name__,flush=True)
        job.build()
        job.verify()
    for name, digest in SPEC['generated'].items():
        if sha(dest/name)!=digest:
            raise ValueError('烘焙结果与 V4.1 不同 '+name)


def validate(source):
    missing = [n for n in SPEC['inputs'] if not (source/n).is_file()]
    for layer in SPEC['layers']:
        if not (source/'layers'/layer/'romfs').is_dir():
            missing.append(layer)
    if missing:
        raise ValueError('缺少 Forest Light 本地素材\n'+'\n'.join(missing))
    for name,digest in SPEC['inputs'].items():
        if sha(source/name)!=digest:
            raise ValueError('与 601 参考版本不匹配 '+name)


def effects(source, out):
    original = source/'RenoDX'
    if not (original/'ReShade.ini').is_file():
        print("未检测到自备 RenoDX，外置效果不可用。")
        return
    target = out/'RenoDX'
    shutil.copytree(original,target,ignore=shutil.ignore_patterns('cache','Screenshots','*.log','*.bak','*.ini.*'))
    paths = {'AddonPath':DEST/'RenoDX','IntermediateCachePath':DEST/'RenoDX/cache','SavePath':DEST/'RenoDX/Screenshots'}
    lines = (original/'ReShade.ini').read_text(encoding='utf-8-sig').splitlines()
    for i,line in enumerate(lines):
        key = line.split('=',1)[0].strip()
        if key in paths:
            lines[i] = key+'='+str(paths[key])
    (target/'ReShade.ini').write_text('\n'.join(lines)+'\n',encoding='utf8')


def install(source,client,data):
    if DEST.exists():
        raise FileExistsError('已有安装，请先备份并移走 PlayerData/Forest601，保留存档。')
    if sha(client/'mhgugame.dll')!=play.BINS['mhgugame.dll']:
        raise ValueError('需要 Enhanced 0.5.0 游戏库')
    play.STATE.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=play.STATE) as tmp:
        out = Path(tmp)/'Forest601'
        layers = out/'layers'
        home = out/'home'
        home.mkdir(parents=True)
        for index,name in enumerate(SPEC['layers']):
            print('准备',name,flush=True)
            original = source/'layers'/name
            if index in (0,4,5):
                # Keep user-provided layers independent of the active installation.
                shutil.copytree(original,layers/name,copy_function=shutil.copyfile)
                continue
            prefix = Path('layers')/name/'romfs/nativeNX/partial'/name/'arc'
            for key in SPEC['inputs']:
                if not Path(key).is_relative_to(prefix):
                    continue
                base = play.arc.read(data/'romfs/nativeNX/arc'/Path(key).relative_to(prefix))
                patch = play.arc.read(source/key)
                if not patch.keys() <= base.keys():
                    raise ValueError('游戏资源不匹配 '+key)
                delta = play.arc.diff(base,base | patch)
                play.arc.verify(base,delta)
                play.arc.write(out/key,delta)
                if base | play.arc.read(out/key) != base | patch:
                    raise ValueError('合并结果不匹配 '+key)
        (layers/'load_order.txt').write_text('\n'.join(SPEC['layers'])+'\n',encoding='utf8')
        bake(data,layers,out/'build')
        for n in ('curl.bin','grove.bin','river.bin','canopy_alpha.bin'):
            shutil.copyfile(source/'build'/n,home/n.replace('_alpha',''))
        for n in ('frontier.wind','river.flow'):
            shutil.copyfile(source/'home'/n,home/n)
        shutil.copyfile(HERE/'video.template',home/'mhgurecomp.ini')
        (out/'local.json').write_text(json.dumps([str(p) for p in (source,client,data)]),encoding='utf8')
        effects(source,out)
        for meta in (out/'build').glob('*.json'):
            info = json.loads(meta.read_bytes())
            info['source_stage'] = str(DEST/Path(info['source_stage']).relative_to(out))
            meta.write_text(json.dumps(info,indent=2),encoding='utf8')
        out.rename(DEST)
    print('601 安装完成。先进入村庄创建角色并存档。')


def session(quick):
    source,client,data = map(Path,json.loads((DEST/'local.json').read_bytes()))
    home = DEST/'home'
    play.HOME = home
    env = play.environment(client,data,quick)
    env = {k:v for k,v in env.items() if not k.upper().startswith(('SDL_','VK_'))}
    env.update(SPEC['env'])
    env.update(MHGU_PIPELIST=str(source/'host/pipelines.list'),MHGU_MODS_DIR=str(DEST/'layers'),
               MHGU_RT_SCENE=str(DEST/'build/rt_scene.bin'),MHGU_PT_ALBEDO=str(DEST/'build/albedo.bin'),
               MHGU_GROVE='1.0',MHGU_FOREST_ULTRA='1',RESHADE_BASE_PATH_OVERRIDE=str(DEST/'RenoDX'),
               TMPDIR=str(home/'tmp'),XDG_CACHE_HOME=str(home/'cache'),CUDA_CACHE_PATH=str(home/'cache/cuda'))
    return source/'host/mhgurecomp.exe',home,env


def main(quick):
    if not DEST.exists():
        print('需要已获授权的 ForestLightV41 素材目录，详见 FOREST.md。')
        source = Path(input('拖入 ForestLightV41 文件夹并回车 > ').strip().strip('"')).resolve()
        if shutil.disk_usage(play.STATE).free < 10 * 1024**3:
            print("建议至少预留 10 GiB 给客户端、资源和运行缓存，空间不足可能导致游戏中止。")
        data = Path(input('拖入含 exefs 和 romfs 的游戏目录 > ').strip().strip('"')).resolve()
        validate(source)
        if not (data/'romfs/nativeNX/arc/stage/m01d/a02.arc').is_file():
            raise ValueError('未找到古代林原始数据')
        client = play.runtime()
        play.check_client(client,data)
        for flag in ('--check-gamelib','--check-rom'):
            subprocess.run([str(client/'mhgurecomp.exe'),flag],cwd=play.HOME,
                           env=play.environment(client,data),check=True)
        install(source,client,data)
        quick = False
    if quick:
        if input('第一栏角色已在村庄存档才可速进。确认请输入 Y > ').strip().lower()!='y':
            return
    exe,home,env = session(quick)
    with (DEST/'session.log').open('ab') as log:
        subprocess.run([str(exe)],cwd=home,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
