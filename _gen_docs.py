# -*- coding: gbk -*-
# Generate README.md and DEVELOPMENT.md as UTF-8
import os
BASE = os.path.dirname(os.path.abspath(__file__))

README = '''# 恶女不才 · EPUB 阅读器

一个基于 Flask + SQLite + ebooklib 的全栈 EPUB 电子书阅读器，支持书架管理、三栏式阅读界面、多主题切换和文字排版自定义。

## ? 功能特性

### ? 书架管理
- **上传 EPUB**：单本上传，自动解析目录与插图
- **导入文件夹**：批量导入指定文件夹内的所有 EPUB
- **扫描新书**：一键扫描 uploads 目录中的新文件
- **多选删除**：进入多选模式，勾选多本书籍后批量删除
- **单本删除**：每本书卡片右上角 × 按钮快速删除

### ? 阅读器
- **三栏式布局**：左侧章节目录 / 中间阅读区 / 右侧设置面板
- **三级目录**：支持三级层级缩进显示，可搜索过滤
- **文字排版**：字体大小（12-32px）、行间距（1.2-3.0）、段间距（0-40px）、页面宽度（400-1200px）
- **字体切换**：宋体 / 黑体 / 楷体
- **阅读主题**：日间 ○ / 夜间 ● / 护眼 ?（独立于界面主题）
- **界面主题**：红黄 / 粉白 / 蓝白 / 浅色渐变 四种界面配色
- **阅读进度**：自动保存章节位置与滚动进度，下次打开自动恢复
- **章节导航**：上一章 / 下一章按钮，支持键盘 ← → 翻章
- **插图显示**：自适应宽度，可一键开关

## ? 快速开始

### 方式一：双击启动（推荐）

1. 双击项目根目录的 **启动.bat**
2. 脚本会自动检测 Python、安装依赖、启动服务
3. 浏览器自动打开 http://localhost:8080
4. 使用完毕后双击 **停止服务.bat** 关闭服务

### 方式二：手动启动

```bash
# 1. 进入项目目录
cd epubReader

# 2. 安装依赖
pip install -r requirements.txt

# 3. 启动服务
python app.py

# 4. 浏览器访问
# http://localhost:8080
```

## ? 使用说明

### 书架操作

| 操作 | 说明 |
|------|------|
| ↑ 上传 EPUB | 点击按钮选择单个 .epub 文件上传 |
| → 导入文件夹 | 输入文件夹路径批量导入（留空则扫描 uploads 目录）|
| ? 扫描新书 | 扫描 uploads 目录中的新 EPUB 文件 |
| ? 多选 | 进入多选模式，勾选书籍后可批量删除 |
| × 删除 | 单本删除（卡片右上角按钮）|

### 阅读器操作

| 操作 | 说明 |
|------|------|
| ≡ 目录 | 展开/收起左侧章节目录 |
| ? 设置 | 展开/收起右侧设置面板 |
| ? 上一章 / 下一章 ? | 翻页按钮，也支持键盘 ← → |
| A- / A+ | 字体大小调整（12-32px）|
| ○ 日间 / ● 夜间 / ? 护眼 | 切换阅读主题 |
| ? 恢复默认 | 重置所有阅读设置 |

### 键盘快捷键

| 按键 | 功能 |
|------|------|
| ← | 上一章 |
| → | 下一章 |

## ? 项目结构

```
epubReader/
├── app.py                 # Flask 后端主程序
├── requirements.txt       # Python 依赖
├── epub_reader.db         # SQLite 数据库（自动生成）
├── uploads/               # EPUB 文件存放目录
├── static/                # 静态资源
│   ├── css/
│   │   ├── themes.css     # 主题变量定义
│   │   ├── shelf.css      # 书架页样式
│   │   └── reader.css     # 阅读页样式
│   ├── js/
│   │   ├── shelf.js       # 书架页交互逻辑
│   │   └── reader.js      # 阅读页交互逻辑
│   └── images/            # EPUB 解析后的图片
├── templates/             # Jinja2 模板
│   ├── base.html          # 基础模板（导航栏 + 主题切换）
│   ├── shelf.html         # 书架页
│   └── reader.html        # 阅读页
├── 启动.bat               # Windows 启动脚本
└── 停止服务.bat           # Windows 停止脚本
```

## ? 技术栈

- **后端**：Python Flask 3.0+
- **数据库**：SQLite 3
- **EPUB 解析**：ebooklib + lxml
- **前端**：原生 HTML / CSS / JavaScript（无框架依赖）
- **模板引擎**：Jinja2

## ? 常见问题

**Q：上传 EPUB 后没有显示？**
A：检查文件是否为标准 .epub 格式，查看终端是否有解析错误日志。

**Q：阅读进度丢失？**
A：进度保存在数据库中，清除数据库会丢失。进度仅在滚动停止 500ms 后保存。

**Q：如何添加更多书？**
A：将 .epub 文件放入 uploads 目录，然后点击「扫描新书」即可。
'''

with open(os.path.join(BASE, 'README.md'), 'w', encoding='utf-8') as f:
    f.write(README)
print('Generated README.md')
