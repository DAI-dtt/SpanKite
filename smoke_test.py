"""Run the actual GUI callbacks on synthetic data in an isolated workspace."""
import os, sys, tempfile, traceback
from pathlib import Path
os.environ["SPANKITE_HOME"]=tempfile.mkdtemp(prefix="kite-")
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from app import *
import app,modules
from PyQt5.QtTest import QTest
import numpy as np
sys.excepthook=lambda *a:(traceback.print_exception(*a),os._exit(4))
app.ask=modules.ask=lambda *_:True
app.tell=modules.tell=lambda _,s:print(s,flush=True)
opened=[]
app.open_local=modules.open_local=lambda p:opened.append(Path(p))
gui=QApplication([])
gui.setStyle("Fusion")
gui.setStyleSheet(STYLE)
w=Studio()
w.resize(1360,820)
w.setAttribute(Qt.WA_DontShowOnScreen)
w.show()
def snapshot(name):
    gui.processEvents()
    if '--screens' in sys.argv:
        w.status.setText("SpanKite    /    合成练习    ·    不含现场数据")
        assert w.grab().save(str(ROOT/'docs'/(name+'.png')))
def wait():
    assert w.busy
    loop=QEventLoop()
    w.tasks.proc.finished.connect(loop.quit)
    QTimer.singleShot(240000,loop.quit)
    loop.exec_()
    gui.processEvents()
    assert not w.busy and (w.tasks.folder/'result.json').is_file(),w.tasks.trainlog.toPlainText()[-1250:]
assert VERSION=="1.0.0"
snapshot('home')
w.demo()
assert len(w.d['photos'])==4
snapshot('review')
w.export_labels()
assert len(list(opened[-1].rglob("*.json")))==8
w.go(4)
t=w.tasks
t.training.setCurrentIndex(1)
t.review_policy.setCurrentIndex(0)
assert not t.training_rows
t.review_policy.setCurrentIndex(1)
t.hold.setCurrentText("B")
t.epochs.setValue(1)
t.res.setCurrentText("256")
assert len(t.training_rows)==4
snapshot('train')
t.train()
wait()
r=w.d['models'][-1]
assert r["direct"] and r["training"]==2 and r["samples"]==2
assert all(a['status']=='待复核' for p in w.d['photos'] for a in p['obs'])
w.go(5)
m=w.model
m.open(str(ROOT/'examples/bridge.obj'))
gui.processEvents()
y,x=np.where(m.view.buffer>=0)
i=np.argmin((y-m.view.height()/2)**2+(x-m.view.width()/2)**2)
m.lst.setCurrentRow(0)
m.edit.click()
QTest.mouseClick(m.view,Qt.LeftButton,pos=QPoint(int(x[i]),int(y[i])))
assert m.items[0][1]['point']['method']=='人工'
snapshot('geometry')
m.four()
assert len(list(opened[-1].glob('*.png')))==4
w.go(6)
snapshot('report')
w.report.export()
out=opened[-1]
assert (out/'巡检复核报告.pdf').read_bytes().startswith(b'%PDF')
assert len(list(out.glob('*.csv')))==3
from docx import Document
assert len(Document(out/'巡检复核报告.docx').inline_shapes)>=4
w.go(0)
w.new_sample()
assert len(w.d['photos'])==1 and w.d['photos'][0]['zone']=='C'
w.d['models']=[]
modules.selectfile=lambda *_:str(Path(r["file"]).with_suffix('.json'))
t.importmodel()
assert t.options[t.model.currentIndex()]['file']==r['file']
t.show_previews()
t.log.clear()
snapshot("infer")
t.infer()
wait()
assert not any('error' in x for x in load(t.folder/'result.json'))
w.close()
print('PASS • 1.0.0 • synthetic train, save/import, predict, 3D and reports')
