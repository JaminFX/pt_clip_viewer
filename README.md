# PT Clip Viewer 3.9.21

Pro Tools 导出文本中的片段时间码查看、合并与复制工具。应用 LOGO 保持原始亮蓝版本。

## 使用软件

- `release/`：当前 Windows 安装包、Mac Universal 2 DMG、Mac 使用说明和校验和。
- Windows 便携版：`dist/pt_clip_viewer/pt_clip_viewer.exe`，请保留同目录 `_internal`，不要只复制单个 EXE。
- 设置中可选择启动时是否弹出打开文件窗口（默认关闭）；主窗口关闭时记住位置与大小，首次启动或旧位置不可见时居中。
- Mac 安装、在系统设置中允许打开及固定到 Dock / 启动列表：见 [Mac 使用说明](Mac使用说明.html)。
- 审核结论与残余风险：见 [安全审核报告](安全审核/安全审核报告.html)。

## 3.9.21 修复

- 复制当前轨道、复制所选、合并多选和合并全部统一执行两项智能合并检查，分别保留提示与自动合并偏好。
- 多轨道复制按轨道名称分组，轨道间相同时间码分别保留，不跨轨道合并。
- 关于页使用软件 LOGO；安装包及便携版内置拖拽组件，用户无需安装 Python 或额外依赖。
- Windows 构建前检查原生拖拽库，构建后启动封装程序验证拖拽加载。

## 新增功能

- 打开新文件默认清空编辑分组中的时间码和撤销记录，保留分组名称；可在设置中关闭。取消或导入失败时保留原内容。
- 绿色“叠加导入”支持多选文件，并始终保留编辑数据。同名轨道合并，同一轨道相同起止时间只保留一次，其他重叠范围和不同轨道保留。
- 单文件拖入替换打开，多文件拖入叠加导入；Command/Control+Shift+O 可叠加导入。

- 编辑抽屉按旧版的单次布局方式收放，窗口随之收窄或恢复，减少连续缩放导致的反复重绘。

- 紫色“复制插件信息”按钮：复制“工程使用插件：”及插件名，按导出列表保留顺序和重复名称；未检测到时提示检查导出插件信息选项。
- 设置中的“未命名分组的复制方式”：可自定义默认名称，或选择留空；无内容的分组跳过；有标题的分组连续排列，仅无标题的分组用空行隔开。

## 构建

需要官方 Python 3.14.10 或更高安全修订版；安装包的最终用户不需要安装 Python。

Windows：安装 Inno Setup 6，然后运行 `powershell -ExecutionPolicy Bypass -File .\build_windows.ps1`。

Mac：运行 `bash build_macos.command`。默认使用 `/Library/Frameworks/Python.framework/Versions/3.14/bin/python3.14`。
主程序与 Python/Tk 以 Universal 2 构建。Intel 的 Tk 9 拖拽库已固定在 `vendor/` 并有哈希清单，原始构建源码提交和许可证一并保留。

依赖安装应使用 `requirements-build.lock` 及 `--require-hashes`，不要只按浮动依赖重新解析。
也可在 GitHub Actions 手动运行 **Build and test macOS Universal 2**，下载 VERIFIED 制品。

## 检查

```text
python verify_copy_merge.py
python verify_release.py
python verify_universal.py
python verify_security.py
python verify_plugins.py
python verify_drawer.py
python verify_imports.py
python verify_scrolling.py
python verify_duplicates.py
python verify_preferences.py
python ui_validation.py build/ui-preview
```

软件不连接后台服务。Mac 目前仍采用 ad-hoc 签名，尚无 Developer ID 签名或 Apple 公证。
详细版本记录见 [CHANGELOG](CHANGELOG.md)。
