"""Create a Mac .app distribution, preserving executable bits in ZIP."""
from pathlib import Path
import sys, zipfile, plistlib, shutil, tempfile
base=Path(__file__).resolve().parents[1]
version=(base/'VERSION').read_text(encoding='utf8').strip()
target=Path(sys.argv[1]).resolve()
target.mkdir(exist_ok=True,parents=True)
bundle=target/f'SpanKite-{version}-macOS-arm64.app.zip'
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/'SpanKite.app/Contents'
    dest=root/'Resources/SpanKite'
    (root/'MacOS').mkdir(parents=True)
    (root/'MacOS/SpanKite').write_bytes((base/'build/mac-launcher').read_bytes().replace(b'\r\n',b'\n'))
    for f in base.rglob('*'):
        rel=f.relative_to(base)
        if rel.parts[0] in ['.git','.github','build'] or '__pycache__' in rel.parts or not f.is_file():continue
        if rel.suffix not in ['.ico','.py','.html','.txt','.md','.obj','.png'] and rel.name not in ('LICENSE','VERSION'):continue
        (dest/rel).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(f,dest/rel)
    info=dict(CFBundleName='SpanKite',CFBundleDisplayName='SpanKite',CFBundleIdentifier='io.github.dai-dtt.spankite',CFBundleExecutable='SpanKite',CFBundleVersion=version,CFBundleShortVersionString=version,CFBundlePackageType='APPL',NSHighResolutionCapable=True,LSMinimumSystemVersion='14.0')
    (root/'Info.plist').write_bytes(plistlib.dumps(info))
    with zipfile.ZipFile(bundle,'w') as zip:
        for f in sorted(root.rglob('*')):
            if f.is_file():
                member=zipfile.ZipInfo(f.relative_to(tmp).as_posix())
                member.create_system=3
                member.external_attr=(0o100755 if f.parent==root/'MacOS' else 0o100644)<<16
                zip.writestr(member,f.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(bundle) as z:
    assert z.testzip() is None
    assert (z.getinfo('SpanKite.app/Contents/MacOS/SpanKite').external_attr>>16)&0o111
    assert z.read('SpanKite.app/Contents/MacOS/SpanKite').startswith(b'#!/bin/bash\n')
    assert plistlib.loads(z.read('SpanKite.app/Contents/Info.plist'))['CFBundleExecutable']=='SpanKite'
print(bundle)
