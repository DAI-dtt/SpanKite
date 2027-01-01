"""Build with CPython 3.10 x64 and the .NET Framework 4.x compiler on Windows."""
import os,sys,zipfile,shutil,subprocess,importlib.metadata as meta
from pathlib import Path
base=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]).resolve()
out.mkdir(parents=True,exist_ok=True)
rt=out/'runtime'
sp=rt/'Lib/site-packages'
compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
def compile_exe(name,extra):
    subprocess.run([str(compiler),'/nologo','/platform:x64','/target:winexe','/optimize+','/codepage:65001','/r:Microsoft.CSharp.dll','/r:System.IO.Compression.dll','/r:System.IO.Compression.FileSystem.dll','/win32icon:'+str(base/'inspect.ico'),'/out:'+str(out/name),*extra,str(base/'build/Windows.cs')],check=True)
def build():
    if sys.version_info[:2]!=(3,10):raise RuntimeError("Use CPython 3.10")
    python=Path(sys.base_prefix)
    if not (sp/'torch').exists():
        subprocess.run([sys.executable,'-m','pip','install','--no-compile','--only-binary=:all:','--target',str(sp),'-r',str(base/'build/windows-requirements.txt')],check=True)
    for f in ['python.exe','pythonw.exe','python310.dll','python3.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt']:
        shutil.copy2(python/f,rt/f)
    for f in ['msvcp140.dll','msvcp140_1.dll','msvcp140_2.dll','concrt140.dll']:
        shutil.copy2(sp/'PyQt5/Qt5/bin'/f,rt/f)
    for folder in ['DLLs','Lib']:
        for p in sorted((python/folder).rglob('*')):
            path=p.relative_to(python)
            if set(path.parts)&{'__pycache__','site-packages','test','tests','ensurepip','idlelib','turtledemo'}:continue
            if p.is_file() and p.suffix in ('.dll','.pyd','.py','.txt','.pem','.dat','.cfg') and not p.name.startswith('_test'):
                (rt/path).parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(p,rt/path)
    (rt/'python310._pth').write_text('.\nDLLs\nLib\nLib/site-packages\n../app\nimport site\n')
    (rt/'qt.conf').write_text('[Paths]\nPrefix=Lib/site-packages/PyQt5/Qt5\nPlugins=plugins\n')
    compile_exe('SpanKite.exe',[])
    compile_exe('setup.stub',['/define:INSTALLER'])
    with zipfile.ZipFile(out/'runtime.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for f in sorted(rt.rglob('*')):
            rel=f.relative_to(rt)
            if set(rel.parts)&{'__pycache__','test','tests','testing_data','bin-scripts'} or rel.parts[:3]==('Lib','site-packages','bin'):continue
            if f.name in ('direct_url.json','RECORD') or f.suffix.lower() in {'.lib','.exp','.whl','.pdb','.pyc','.pyo','.obj','.log','.pth'}: continue
            if f.is_file():z.write(f,'rt/'+rel.as_posix())
        z.write(out/'SpanKite.exe','SpanKite.exe')
        print('Runtime',len(z.infolist()),sum(i.file_size for i in z.infolist()),flush=True)
def assemble():
    v=(base/'VERSION').read_text().strip()
    name='SpanKite-'+v+'-Windows-x64-Setup.exe'
    target=out/name
    shutil.copyfile(out/'setup.stub',target)
    # Prefix the zip and shift offsets for ZipArchive on Windows.
    with zipfile.ZipFile(out/'runtime.zip') as src, target.open('ab') as stream:
        with (out/'runtime.zip').open('rb') as fin:
            shutil.copyfileobj(fin,stream,1024*1024)
    with zipfile.ZipFile(target,'a',compression=zipfile.ZIP_DEFLATED) as z:
        for f in sorted(base.rglob('*')):
            p=f.relative_to(base)
            if p.parts[0] in ('.git','.github','build') or '__pycache__' in p.parts or not f.is_file():continue
            if p.suffix.lower() not in {'.ico','.html','.png','.md','.txt','.py','.obj'} and f.name not in ('LICENSE','VERSION'):continue
            z.write(f,'app/'+p.as_posix())
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        assert 'rt/python310._pth' in z.namelist()
        assert z.read('app/VERSION').decode().strip()==v
    print(target,target.stat().st_size)
if __name__=='__main__':
    if '--reuse' not in sys.argv: build()
    if '--runtime-only' not in sys.argv:assemble()
