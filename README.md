<p align="center"><img src="docs/kite.png" width="86" alt="SpanKite"></p>
<h1 align="center">SpanKite</h1>
<p align="center"><b>无人机影像巡检工作站</b><br>Visible & thermal inspection for bridges, roads and building facades</p>

[下载 v1.0.0 / Releases](https://github.com/DAI-dtt/SpanKite/releases/tag/v1.0.0) · [操作手册](GUIDE.md) · [术语](GLOSSARY.md) · [GPL-3.0](LICENSE) · [依赖说明](THIRD_PARTY.md)

将无人机可见光和红外照片按检查区域整理，在同一工作站内完成标注、训练、检测、三维补点及报告导出。应用界面和图文教程为中文，处理在本机完成。

**v1.0.0 支持直接训练。** 操作者可以在「训练评估」把「人工复核」选为「直接训练（含待复核）」。待复核标注保留原状态。需要严格复核时可以切回「仅已复核」。

![SpanKite 双图复核界面，使用软件生成的演示数据](docs/review.png)

## 适合哪些工作

| 场景 | 操作 | 可交付成果 |
|---|---|---|
| 桥梁巡检 | 按桥跨和构件组织影像，核对同一部位的多视角标记 | 影像记录、人工三维点位、四视图 |
| 路面调查 | 按路段分组，框选或勾画裂缝、破损区域 | LabelMe 标注、分组统计、巡检报告 |
| 外墙保温排查 | 比对红外与可见光影像，标出疑似热异常 | 待复核候选、标定后的投影估算 |
| 科研和教学 | 按区域留出验证样本，训练和比较模型 | 模型权重、像素级指标、可复查的记录 |

## 安装与下载

在 [Releases](https://github.com/DAI-dtt/SpanKite/releases) 选择平台。下载后核对 SHA-256。安装文件未进行商业代码签名。

| 文件 | 运行条件 |
|---|---|
| Windows-x64-Setup.exe | Windows 10/11 x64，.NET Framework 4.8，预留 5 GB。含离线 CPU 环境，安装到新的短路径 |
| Windows-x64.zip | 便携版。完整解压后双击 SpanKite.exe，无需另装 Python |
| macOS-arm64.app.zip | Apple Silicon，建议 macOS 14+。先安装 [Python 3.11](https://www.python.org/downloads/macos/)，再解压并把应用移入「应用程序」。首次启动联网安装依赖，未公证、未经 Mac 实机验证 |
| Source.zip | 源码、教程、合成示例与构建脚本，不含依赖 |

Windows 首次使用可直接点首页「全流程教程」。所有平台也可在解压后的源码目录中打开 **docs/guide.html**，图片需要保留在同一目录。项目数据在「项目目录」可查，原片与外部模型请单独备份。

## 第一次训练

1. 点「打开合成示例」，打开四组带标注的合成双图。
2. 在「训练评估」选可见光识别，留出 B 组，1 轮，边长 256，选「直接训练（含待复核）」。确认只训练表面污渍。
3. 查看统计。此时训练 2 组、留出 2 组，使用 4 条待复核标注。点「训练新版本」。
4. 回到「项目」点「练习新图」，选择刚训练的版本开始检测。第 5 组照片没有用于训练，短训练可能检出 0 条。
5. 回原合成项目，在「三维定位」点击「合成桥梁」，选择记录后手动补点。到「统计报告」导出 Word、PDF 和 CSV。

![选择直接训练](docs/train.png)

## 运行源码

推荐 64 位 Python 3.11。Windows 使用 PowerShell，在源码根目录运行

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
~~~

macOS 使用终端，在源码根目录运行

~~~bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
~~~

可用同一个虚拟环境执行 `python smoke_test.py`，在临时目录验证合成标注、直接训练、权重重载、检测、三维标记与导出。运行前请激活虚拟环境或指定环境中的 Python 完整路径。

## 数据和模型边界

- 公开版使用 InspectNet-1。导入与项目类型匹配的 model.json 及同目录 model.pt，仅使用可信来源。可见光、红外及已配准的双图分别训练。
- 不提供实拍样本、研究权重、现场网格、第三方专用检测引擎或自动空三投影。自有 OBJ、GLB、PLY 需带三角面。三维模块支持手动定位。
- 项目快照和导出文件可能包含绝对路径与敏感资料。发送报告前请检查。伪标签一致性不能表示真实检出率。实际病害性质、尺度与安全状态需要独立核查。

## Building and contributing

SpanKite is a local desktop tool with a Chinese interface. Train from your own annotations or use the procedural example. No inspection model is supplied. Use the synthetic test before proposing changes. Please keep identifiable photos, coordinates and model weights out of issues and pull requests.

Build from a clean checkout, using **an output directory outside the checkout**. For Windows use CPython 3.10 x64 and .NET Framework 4.8. For the Mac launcher ZIP use Python 3.10 or newer.

~~~text
python build/windows.py ../output
python build/mac.py ../output
~~~

See [build notes](BUILD.md), [third-party packages](THIRD_PARTY.md) and [license](LICENSE).
