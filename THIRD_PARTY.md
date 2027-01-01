# Components and source

SpanKite's own code and synthetic fixtures are provided under GPL-3.0-only. The distribution does not include field imagery, pre-trained weights, private reconstruction meshes, proprietary survey engines or project databases. Third-party packages retain their individual terms. The macOS launcher obtains its dependencies separately.

Windows packages include a CPython 3.10 runtime and CPU builds. Package notices are in rt/LICENSE.txt, rt/Lib/site-packages and the corresponding distribution metadata. For the exact software versions see build/windows-lock.txt. For source and license texts see

- [CPython](https://www.python.org/downloads/source/) and [PSF license](https://docs.python.org/3/license.html)
- [PyQt5](https://pypi.org/project/PyQt5/5.15.11/#files) and [SIP](https://pypi.org/project/PyQt5-sip/), under GNU GPL v3 for this distribution
- [Qt 5.15.2 source](https://download.qt.io/archive/qt/5.15/5.15.2/single/) · [Qt licensing](https://doc.qt.io/qt-5/licensing.html). The dynamically loaded Qt libraries are located in rt/Lib/site-packages/PyQt5/Qt5 and may be replaced by compatible builds. [LGPL v3](https://www.gnu.org/licenses/lgpl-3.0.html).
- [PyTorch](https://github.com/pytorch/pytorch/tree/v2.8.0), [NumPy](https://github.com/numpy/numpy), [SciPy](https://github.com/scipy/scipy), [OpenCV](https://github.com/opencv/opencv-python), [Pillow](https://github.com/python-pillow/Pillow), [trimesh](https://github.com/mikedh/trimesh)
- [python-docx](https://github.com/python-openxml/python-docx), [lxml](https://github.com/lxml/lxml), [ReportLab](https://pypi.org/project/reportlab/)
- Other Python dependencies can be retrieved by distribution name and pinned version from [PyPI](https://pypi.org/). Binary wheels may include additional licensed components. The Microsoft Visual C++ runtime is distributed with the Python and Qt binaries under their applicable redistribution terms.

The launcher does not bundle third-party training data or require a cloud inspection service.
