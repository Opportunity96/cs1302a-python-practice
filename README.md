# CS1302A Python 刷题室

**[在线刷题 · 直接进入第 1 题](https://opportunity96.github.io/cs1302a-python-practice/#q1)** · [Python 数据结构教程](https://opportunity96.github.io/cs1302a-python-practice/#tutorial)

打开网页即可写代码和运行评测。

这是一套原创模拟练习。首页是给有 C++ 基础的同学看的中文 Python 数据结构教程。题面用英文，提示、讲解和参考解可按需要展开。

## 使用方法

1. 打开上方的在线刷题链接。想离线使用时，下载仓库根目录的 `index.html`，用 Chrome 或 Edge 打开。
2. 在左侧选难度，再点任意题目。也可以只看「装饰器 × 生成器」或数据结构与算法题。
3. 在 **Answer** 中完成函数，点「跑样例」或「评测全部」。测试代码由页面运行，编辑器只需要放你的解法。
4. 对照 **Expected / Got** 和错误行。卡住时，展开提示、中文讲解或完整测试。

HTML 内置 Python 3，可以断网评测。第一次点击评测时会启动 Python，同一个页面会复用已启动的环境。代码和进度保存在当前浏览器，代码在本机执行。更新下载版时用同名文件替换原文件，并继续用同一个浏览器打开，有助于保留草稿和进度。

## 题量与难度

| 难度 | 题号 | 题量 | 装饰器和生成器 | 数据结构与算法 |
| --- | --- | ---: | ---: | ---: |
| 基础 | 1–20 | 20 | 12 | 8 |
| 提高 | 21–32 | 12 | 7 | 5 |
| 进阶 | 33–38 | 6 | 4 | 2 |
| 压轴 | 39–40 | 2 | 2 | 0 |

基础以嵌套字典和简单包装为起点。提高加入函数叠加、辅助状态和读到哪里停在哪里。进阶给出多个生成器交错推进或跨调用共享状态等要求。最后两题分别考递归事件顺序和多个生成器如何读同一个源。

## 命令行评测

解压完整仓库后，用已安装的 Python 3.9 或以上运行。Windows 如果习惯使用 `py`，把下面的 `python` 换成 `py` 即可。

```sh
python judge.py list
python judge.py test 1 answer.py
python judge.py verify
```

`answer.py` 是你自己保存的解答，`verify` 用于核对全部参考解。测试在本机运行，请只运行自己信任的 Python 文件。

## 在自己的账号下发布副本（可选）

这部分供想在自己的 GitHub 账号下托管独立副本的人使用。

1. 在 GitHub 新建一个仓库，例如 `cs1302a-python-practice`。
2. 把解压出的文件放在新仓库的根目录，让 `index.html` 与 `README.md` 并排。
3. 在仓库打开 **Settings → Pages**，选择 **Deploy from a branch → main → /(root)**，然后保存。
4. 等待 Pages 发布完成，在同一页点击 GitHub 给出的访问地址。GitHub Free 可用公开仓库发布。

[GitHub Pages 官方操作说明](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

## 改题或扩展

题面、测试和参考解由三个 `bank_*.py` 文件生成。改完后运行 `python build.py` 重新生成 `problems.json` 和单文件 `index.html`，再运行 `python judge.py verify` 检查参考解。

内置运行时取自 [Pyodide 0.27.7 官方核心包](https://github.com/pyodide/pyodide/releases/tag/0.27.7)，其中的 Python 版本为 3.12.7。`vendor/pyodide/` 包含构建网页用的文件和许可证。源代码见 [Pyodide](https://github.com/pyodide/pyodide/tree/0.27.7) 和 [CPython](https://github.com/python/cpython/tree/v3.12.7)。
