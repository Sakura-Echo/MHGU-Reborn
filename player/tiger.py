"""Rebuild the amber6 Tigrex and spindrift3 snow overlay from local ARC inputs."""
import hashlib, json, subprocess, tempfile
from pathlib import Path
import play

DEST = play.STATE/'Tiger608'
INPUTS = {
    'enemy/em032_00.arc': '5a09f9752c348c17994fcc368cfb35c4d7fa65d1486bea54c05de9d514db392a',
    'stage/m03n/a08.arc': '153262d9b7205da1190ef67657405bb5a06d3c8292651691e1943725cc0ebd30'
}


def build(data, files):
    if len(files)!=len(INPUTS):
        raise ValueError('需要轰龙和雪山两份本地 ARC')
    with tempfile.TemporaryDirectory(dir=play.STATE) as tmp:
        out = Path(tmp)/'Tiger608'
        layer = 'Amber6Snow'
        for (key,digest),path in zip(INPUTS.items(),files):
            if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
                raise ValueError('版本不符 '+path.name)
            base = play.arc.read(data/'romfs/nativeNX/arc'/key)
            patch = play.arc.read(path)
            if not patch.keys() <= base.keys():
                raise ValueError('未知条目 '+key)
            delta = play.arc.diff(base,base | patch)
            play.arc.verify(base,delta)
            target = out/'mods'/layer/'romfs/nativeNX/partial'/layer/'arc'/key
            play.arc.write(target,delta)
            if (base | play.arc.read(target)) != (base | patch):
                raise ValueError('合并验证失败 '+key)
        (out/'mods/load_order.txt').write_text(layer+'\n',encoding='utf8')
        out.rename(DEST)


def session():
    config = json.loads(play.CONFIG.read_bytes())
    client,data = Path(config['client']),Path(config['data'])
    env = play.environment(client,data,quick=True)
    env.update(MHGU_MODS_DIR=str(DEST/'mods'),MHGU_QUICKHUNT='608',MHGU_START_AREA='8')
    return client/'mhgurecomp.exe', play.HOME, env


def main():
    if not play.CONFIG.exists():
        print('请先使用 Play.cmd 建立普通玩家版的独立存档。')
        return
    if not DEST.exists():
        files = [Path(input('请拖入 '+name+' > ').strip().strip('"')) for name in ('amber6 em032_00.arc','spindrift3 m03n_a08_spindrift3.arc')]
        build(Path(json.loads(play.CONFIG.read_bytes())['data']),files)
    if input('第一栏角色已在村庄存档才可速进。确认请输入 Y > ').strip().lower()!='y':
        return
    exe,home,env = session()
    with (DEST/'session.log').open('ab') as log:
        subprocess.run([str(exe)],cwd=home,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
