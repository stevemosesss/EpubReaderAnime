# 开发文档 · EPUB 阅读器

> 本文档面向新手开发者，从技术架构、环境搭建到各模块实现细节逐一讲解。

---

## 目录

1. [技术架构概述](#1-技术架构概述)
2. [项目目录结构](#2-项目目录结构)
3. [环境搭建与依赖安装](#3-环境搭建与依赖安装)
4. [数据库设计](#4-数据库设计)
5. [后端架构详解](#5-后端架构详解)
6. [前端架构：模板与主题系统](#6-前端架构模板与主题系统)
7. [书架页面架构](#7-书架页面架构)
8. [阅读器三栏布局与三级目录](#8-阅读器三栏布局与三级目录)
9. [文字排版调整实现](#9-文字排版调整实现)
10. [阅读主题与界面主题](#10-阅读主题与界面主题)
11. [阅读进度保存与恢复](#11-阅读进度保存与恢复)
12. [响应式设计](#12-响应式设计)
13. [扩展指南](#13-扩展指南)
14. [编码注意事项](#14-编码注意事项)

---

## 1. 技术架构概述

本项目是一个**全栈 EPUB 电子书阅读器**，采用经典的前后端不分离架构：

```
┌─────────────────────────────────────────┐
│              浏览器（前端）               │
│  原生 HTML + CSS + JavaScript（无框架）  │
├─────────────────────────────────────────┤
│            Flask（后端 Web 框架）         │
│  路由渲染模板 / 提供 JSON API            │
├─────────────────────────────────────────┤
│          SQLite（数据持久化）             │
│  books / chapters / images / progress   │
├─────────────────────────────────────────┤
│       ebooklib + lxml（EPUB 解析）       │
│  读取 .epub → 提取目录/章节/图片         │
└─────────────────────────────────────────┘
```

### 技术选型理由

| 技术 | 用途 | 选择理由 |
|------|------|----------|
| Flask | Web 框架 | 轻量、学习成本低、适合中小型项目 |
| SQLite | 数据库 | 零配置、单文件、无需安装数据库服务 |
| ebooklib | EPUB 解析 | Python 生态最成熟的 EPUB 库 |
| lxml | XML 解析 | 高性能解析 EPUB 内部的 XHTML/NCX |
| 原生前端 | UI 实现 | 无构建步骤、无框架依赖、便于教学 |

### 数据流

```
用户上传 .epub
    ↓
Flask 接收文件 → 保存到 uploads/
    ↓
ebooklib 解析 EPUB 结构
    ↓
提取：书名/作者 → books 表
      章节内容 → chapters 表
      图片资源 → static/images/{book_id}/
    ↓
用户访问 /read/{book_id}
    ↓
Flask 查询数据库 → 渲染 reader.html
    ↓
前端 JS 通过 API 加载章节内容 / 保存阅读进度
```

---

## 2. 项目目录结构

```
epubReader/
├── app.py                  # ★ 后端主程序（Flask 路由 + EPUB 解析 + 数据库操作）
├── requirements.txt        # Python 依赖清单
├── epub_reader.db          # SQLite 数据库（首次运行自动生成）
├── 启动.bat                # Windows 一键启动脚本
├── 停止服务.bat            # Windows 停止脚本
│
├── uploads/                # 用户上传的 .epub 原始文件存放目录
│
├── static/                 # 静态资源目录（Flask 自动服务）
│   ├── css/
│   │   ├── themes.css      # ★ 主题系统：界面主题 + 阅读主题的 CSS 变量
│   │   ├── shelf.css       # 书架页样式
│   │   └── reader.css      # 阅读页样式（三栏布局 + 响应式）
│   ├── js/
│   │   ├── shelf.js        # 书架页交互（上传/导入/扫描/多选删除）
│   │   └── reader.js       # 阅读页交互（目录/翻章/排版/进度）
│   └── images/             # EPUB 解析出的图片，按 book_id 分子目录
│       └── {book_id}/
│           ├── 0.jpg
│           └── 1.png
│
└── templates/              # Jinja2 模板目录
    ├── base.html           # ★ 基础模板（导航栏 + 主题切换器 + 模板继承）
    ├── shelf.html          # 书架页（继承 base.html）
    └── reader.html         # 阅读页（继承 base.html）
```

> **★ 标记的文件是核心文件，建议优先阅读。**

---

## 3. 环境搭建与依赖安装

### 3.1 前置要求

- **Python 3.8+**（推荐 3.12）
- **pip**（Python 包管理器，随 Python 一起安装）
- **Windows / macOS / Linux** 均可

### 3.2 依赖说明

`requirements.txt` 内容：

```
Flask>=3.0        # Web 框架
ebooklib>=0.18    # EPUB 文件解析库
lxml>=4.9         # XML/XHTML 解析（ebooklib 依赖）
```

### 3.3 手动安装步骤

```bash
# 1. 进入项目目录
cd epubReader

# 2.（推荐）创建虚拟环境
python -m venv venv

# 3. 激活虚拟环境
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# 4. 安装依赖
pip install -r requirements.txt

# 5. 启动服务
python app.py
```

启动后终端会显示：
```
扫描 uploads 目录...
启动服务器: http://localhost:8080
 * Running on http://127.0.0.1:8080
```

### 3.4 启动脚本说明

`启动.bat` 自动完成以下步骤：
1. 检测系统 Python 是否可用
2. 运行 `pip install -r requirements.txt` 安装依赖
3. 后台启动 `python app.py`
4. 轮询 http://localhost:8080 直到服务就绪
5. 自动打开浏览器

---

## 4. 数据库设计

使用 SQLite，数据库文件为 `epub_reader.db`，包含 4 张表：

### 表结构

```sql
-- 书籍表：每本 EPUB 对应一条记录
CREATE TABLE books (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT UNIQUE NOT NULL,     -- EPUB 文件名（唯一标识）
    title TEXT,                        -- 书名（从 EPUB 元数据提取）
    author TEXT,                       -- 作者
    description TEXT,                  -- 简介
    cover TEXT,                        -- 封面图路径（如 /static/images/1/0.jpg）
    chapter_count INTEGER DEFAULT 0,   -- 章节总数
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 章节表：每章对应一条记录
CREATE TABLE chapters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER,                   -- 所属书籍 ID（外键）
    level INTEGER DEFAULT 1,           -- 目录层级（1/2/3 级）
    title TEXT,                        -- 章节标题
    order_index INTEGER,               -- 排序序号
    content_html TEXT,                 -- 章节正文 HTML
    source_path TEXT,                  -- EPUB 内源文件路径
    FOREIGN KEY (book_id) REFERENCES books(id)
);

-- 图片表：章节与图片的关联
CREATE TABLE images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER,
    chapter_id INTEGER,                -- 关联章节（可为空）
    image_path TEXT,                   -- 图片访问路径
    alt_text TEXT,
    FOREIGN KEY (book_id) REFERENCES books(id)
);

-- 阅读进度表：每本书一条进度记录
CREATE TABLE reading_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER,
    chapter_id INTEGER,                -- 上次阅读的章节
    scroll_position INTEGER DEFAULT 0, -- 滚动位置（像素）
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (book_id) REFERENCES books(id)
);
```

### 表关系

```
books (1) ──→ (N) chapters    一本书有多个章节
books (1) ──→ (N) images       一本书有多张图片
books (1) ──→ (1) progress     一本书一条阅读进度
```

数据库初始化在 `app.py` 的 `init_db()` 函数中，应用启动时自动调用。

---

## 5. 后端架构详解

### 5.1 应用入口

`app.py` 是唯一的后端文件，结构如下：

```python
# 配置
app = Flask(__name__, template_folder='templates', static_folder='static')
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 上传上限 100MB

# 启动
if __name__ == '__main__':
    init_db()           # 初始化数据库
    scan_uploads()      # 扫描 uploads 目录
    app.run(port=8080)  # 启动服务
```

### 5.2 路由总览

| 路由 | 方法 | 说明 |
|------|------|------|
| `/` | GET | 书架页（首页） |
| `/read/<book_id>` | GET | 阅读页 |
| `/api/books` | GET | 获取所有书籍列表 |
| `/api/books/<id>/toc` | GET | 获取书籍目录 |
| `/api/chapters/<id>` | GET | 获取章节内容 |
| `/api/books/<id>/progress` | GET/POST | 获取/保存阅读进度 |
| `/api/upload` | POST | 上传单个 EPUB |
| `/api/import-folder` | POST | 导入文件夹 |
| `/api/scan` | POST | 扫描 uploads 目录 |
| `/api/books/<id>` | DELETE | 删除单本书 |
| `/api/books/batch-delete` | POST | 批量删除多本书 |

### 5.3 EPUB 解析流程

核心函数 `import_epub_file(filepath, filename)`：

```python
def import_epub_file(filepath, filename=None):
    # 1. 读取 EPUB
    book = epub.read_epub(filepath)

    # 2. 提取元数据（书名、作者、简介）
    title = book.get_metadata('DC', 'title')[0][0]
    author = book.get_metadata('DC', 'creator')[0][0]

    # 3. 提取图片资源 → 保存到 static/images/{book_id}/
    img_items = [it for it in book.get_items() if it.get_type() == 1]
    for item in img_items:
        # 保存图片文件，建立 src 映射表
        image_map[old_src] = new_src

    # 4. 解析目录（toc + ncx）→ 获得 [{level, title, href}, ...]
    nav_items = parse_epub_nav(book)

    # 5. 逐章提取内容
    for nav in nav_items:
        raw_html = source_item.get_content()      # 原始 XHTML
        clean_html = clean_html(raw_html, image_map)  # 清理 + 替换图片路径
        # 写入 chapters 表

    # 6. 更新 chapter_count
```

### 5.4 HTML 清理

`clean_html()` 函数负责将 EPUB 内的 XHTML 转换为可安全显示的 HTML：

```python
def clean_html(html_content, image_map=None):
    # 移除 <style>、<script>、<link>、<meta>、<title> 标签
    # 将 <body> 转换为 <div class="chapter-content">
    # 替换图片 src 路径（从 EPUB 内部路径 → /static/images/...）
    return html_content
```

### 5.5 批量删除 API

```python
@app.route('/api/books/batch-delete', methods=['POST'])
def api_batch_delete_books():
    data = request.get_json(silent=True) or {}
    book_ids = data.get('ids', [])
    # 逐本删除：chapters、images、progress、books 表记录
    # 删除图片目录 static/images/{book_id}/
    # 删除 uploads/ 中的 EPUB 源文件
    return jsonify({'status': 'ok', 'deleted': deleted})
```

---

## 6. 前端架构：模板与主题系统

### 6.1 模板继承

使用 Jinja2 模板继承，`base.html` 是基础模板：

```html
<!-- base.html 结构 -->
<header class="top-nav">          <!-- 导航栏（所有页面共享）-->
  <a href="/" class="nav-brand">  <!-- 品牌 LOGO -->
  <nav class="nav-links">         <!-- 导航链接 -->
  <div class="theme-switcher">    <!-- 界面主题切换器 -->
</header>
<main class="main-wrap">
  {% block content %}{% endblock %}  <!-- 子模板填充此处 -->
</main>
```

子模板通过 `{% extends "base.html" %}` 继承，只需填充 `content` 块：

```html
<!-- shelf.html -->
{% extends "base.html" %}
{% block content %}
  <!-- 书架内容 -->
{% endblock %}
```

### 6.2 双主题系统

项目有**两套独立的主题系统**：

#### 界面主题（data-ui-theme）

影响整个网站的 UI 框架（导航栏、卡片、按钮等），通过 `<html>` 标签的 `data-ui-theme` 属性切换：

```css
/* themes.css 中定义 4 套界面主题的 CSS 变量 */
[data-ui-theme="red-gold"] {
  --bg-base: #1a0a0a;
  --primary: #C62828;
  --accent-bright: #FFD54F;
  /* ... */
}
[data-ui-theme="pink-white"] { /* ... */ }
[data-ui-theme="blue-white"] { /* ... */ }
[data-ui-theme="light-gradient"] { /* ... */ }
```

切换逻辑在 `base.html` 的内联脚本中：

```javascript
document.querySelectorAll('.theme-dot').forEach(function (d) {
  d.addEventListener('click', function () {
    var t = d.dataset.uiTheme;
    document.documentElement.setAttribute('data-ui-theme', t);
    localStorage.setItem('uiTheme', t);  // 持久化到 localStorage
  });
});
```

#### 阅读主题（data-reader-theme）

仅影响阅读区的背景色和文字颜色，通过 `<html>` 标签的 `data-reader-theme` 属性切换：

```css
[data-reader-theme="light"] { --reader-bg: #fffaf0; --reader-text: #2c2c2c; }
[data-reader-theme="night"] { --reader-bg: #1a1a1a; --reader-text: #d0d0d0; }
[data-reader-theme="sepia"] { --reader-bg: #f5ecd7; --reader-text: #5b4636; }
```

> **关键理解**：界面主题管"框架"，阅读主题管"阅读区"，两者独立切换、互不影响。

---

## 7. 书架页面架构

### 7.1 页面结构

`shelf.html` 渲染书架页：

```html
<div class="shelf-header">
  <h1>? 我的书架</h1>
  <div class="shelf-actions">
    <label>↑ 上传 EPUB</label>
    <button>→ 导入文件夹</button>
    <button>? 扫描新书</button>
    <button id="multiSelectBtn">? 多选</button>  <!-- 多选模式入口 -->
  </div>
</div>

<!-- 批量操作工具栏（多选模式下显示）-->
<div class="batch-toolbar" id="batchToolbar" style="display:none;">
  <input type="checkbox" id="selectAllCheckbox"> 全选
  <span>已选 <b id="selectedCount">0</b> 本</span>
  <button id="batchDeleteBtn">× 删除选中</button>
  <button id="batchCancelBtn">取消多选</button>
</div>

<!-- 书籍网格 -->
<div class="book-grid">
  {% for book in books %}
  <div class="book-card">
    <label class="book-checkbox">  <!-- 多选复选框 -->
      <input type="checkbox" class="book-select">
    </label>
    <a href="/read/{{ book.id }}">
      <div class="book-cover">...</div>
    </a>
    <button class="book-delete">×</button>  <!-- 单本删除 -->
  </div>
  {% endfor %}
</div>
```

### 7.2 多选删除实现原理

`shelf.js` 中的多选逻辑：

```javascript
var multiSelectMode = false;

function toggleMultiSelect(on) {
  multiSelectMode = on;
  // 1. 显示/隐藏每本书的复选框
  document.querySelectorAll('.book-checkbox').forEach(cb => cb.style.display = on ? '' : 'none');
  // 2. 显示/隐藏批量工具栏
  batchToolbar.style.display = on ? '' : 'none';
  // 3. 隐藏单本删除按钮（避免误触）
  document.querySelectorAll('.book-delete').forEach(btn => btn.style.display = on ? 'none' : '');
  // 4. 清空所有选中状态
  document.querySelectorAll('.book-select').forEach(cb => cb.checked = false);
}

// 批量删除：收集选中的 ID → 调用 API → 刷新页面
batchDeleteBtn.addEventListener('click', function () {
  var ids = [...document.querySelectorAll('.book-select:checked')].map(cb => cb.dataset.bookId);
  if (!confirm('确认删除选中的 ' + ids.length + ' 本书吗？')) return;
  fetch('/api/books/batch-delete', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ids: ids })
  }).then(r => r.json()).then(data => {
    if (data.status === 'ok') { toast('已删除'); location.reload(); }
  });
});
```

### 7.3 上传与导入

```javascript
// 上传：FormData + fetch
uploadInput.addEventListener('change', function () {
  var formData = new FormData();
  formData.append('file', file);
  fetch('/api/upload', { method: 'POST', body: formData });
});

// 导入文件夹：传入路径
fetch('/api/import-folder', {
  method: 'POST',
  body: JSON.stringify({ path: path })
});
```

---

## 8. 阅读器三栏布局与三级目录

### 8.1 三栏 Grid 布局

`reader.html` 定义三栏式布局，`reader.css` 用 CSS Grid 实现：

```css
.reader-container {
  display: grid;
  grid-template-columns: 260px 1fr 240px;  /* 左目录 + 中阅读 + 右设置 */
  flex: 1;
  min-height: 0;  /* 关键：允许子项收缩 */
}
```

```
┌──────────┬─────────────────────┬──────────┐
│ 左栏      │     中栏（阅读主区）  │ 右栏      │
│          │                     │          │
│ ? 章节目录 │   [≡ 目录] [?上一章]  │ ? 阅读设置 │
│          │   [书名]    [下一章?] │          │
│ ? 搜索... │                     │ ? 排版设置 │
│          │   章节标题            │   字体大小 │
│ ◆ 第一章  │                     │   行间距   │
│ ○ 1.1 节  │   正文内容...         │   段间距   │
│ ○ 1.2 节  │   正文内容...         │          │
│ ◇ 第二章  │   正文内容...         │ ? 阅读主题 │
│          │                     │   ○日间    │
│          │   [? 上一章] [下一章 ?]│   ●夜间    │
│ ← 返回书架│                     │   ?护眼   │
│          │   ▓▓▓▓▓▓▓??? 45%    │          │
│          │                     │ ? 恢复默认 │
└──────────┴─────────────────────┴──────────┘
   260px           1fr(自适应)         240px
```

### 8.2 侧栏折叠

通过 `.collapsed` CSS 类控制折叠：

```css
.sidebar.collapsed {
  width: 0 !important;
  border: none;
}
.sidebar.collapsed > * { display: none; }
```

JavaScript 切换：

```javascript
window.toggleTOC = function () {
  document.getElementById('sidebarTOC').classList.toggle('collapsed');
};
```

### 8.3 三级目录渲染

`reader.js` 的 `renderTOC()` 函数负责渲染目录树：

```javascript
function renderTOC() {
  var toc = READER_CONFIG.tocData;  // 从后端注入的目录数据
  var html = '';
  toc.forEach(function (item, idx) {
    // 根据 level 分配 CSS 类（level-1/2/3），实现三级缩进
    var cls = 'toc-item level-' + (item.level || 1);
    // 层级指示符：◆ 一级 / ◇ 二级 / ○ 三级
    var indicator = item.level === 1 ? '◆' : item.level === 2 ? '◇' : '○';
    html += '<div class="' + cls + '" data-id="' + item.id + '">' +
            '<span class="toc-level-indicator">' + indicator + '</span>' +
            '<span class="toc-title">' + item.title + '</span></div>';
  });
  tocTree.innerHTML = html;
}
```

对应的 CSS 三级缩进：

```css
.toc-item.level-1 { padding-left: 12px; }
.toc-item.level-2 { padding-left: 28px; font-size: 12px; opacity: 0.9; }
.toc-item.level-3 { padding-left: 44px; font-size: 12px; opacity: 0.75; }
```

### 8.4 章节加载

点击目录项或翻章时调用 `loadChapter(chapterId)`：

```javascript
function loadChapter(chapterId) {
  fetch('/api/chapters/' + chapterId)
    .then(r => r.json())
    .then(data => {
      // 构建章节 HTML：标题 + 正文 + 插图 + 导航按钮
      var html = '<h1 class="chapter-title">' + data.title + '</h1>';
      html += data.content;
      // 上一章/下一章导航
      if (data.prev_id) html += '<button onclick="loadChapter(' + data.prev_id + ')">? ' + prevTitle + '</button>';
      if (data.next_id) html += '<button onclick="loadChapter(' + data.next_id + ')">' + nextTitle + ' ?</button>';
      content.innerHTML = html;
    });
}
```

---

## 9. 文字排版调整实现

### 9.1 设置数据结构

所有阅读设置存储在一个对象中，持久化到 `localStorage`：

```javascript
var DEFAULTS = {
  fontSize: 18,          // 字体大小 px
  lineHeight: 1.8,       // 行间距倍数
  paragraphMargin: 16,   // 段间距 px
  pageWidth: 800,        // 内容最大宽度 px
  readerTheme: 'light',  // 阅读主题
  fontFamily: 'serif',   // 字体族
  showImages: true       // 是否显示插图
};

function loadSettings() {
  var saved = JSON.parse(localStorage.getItem('readerSettings') || '{}');
  // 合并默认值与已保存值
}
```

### 9.2 应用设置到 DOM

`applySettings()` 函数将设置实际应用到页面元素：

```javascript
function applySettings() {
  // 1. 字体大小
  content.style.fontSize = cfg.fontSize + 'px';

  // 2. 行间距
  content.style.lineHeight = cfg.lineHeight;

  // 3. 字体族
  var fontFamily = cfg.fontFamily === 'kaiti' ? '"KaiTi","楷体",serif'
                  : cfg.fontFamily === 'sans-serif' ? '"Microsoft YaHei",sans-serif'
                  : '"SimSun","宋体",serif';
  content.style.fontFamily = fontFamily;

  // 4. 段间距（通过 CSS 变量传递）
  content.style.setProperty('--paragraph-margin', cfg.paragraphMargin + 'px');

  // 5. 页面宽度（控制每个子元素的最大宽度）
  var children = content.children;
  for (var i = 0; i < children.length; i++) {
    children[i].style.maxWidth = cfg.pageWidth + 'px';
  }

  // 6. 阅读主题
  document.documentElement.setAttribute('data-reader-theme', cfg.readerTheme);

  // 7. 同步控件显示（滑块、按钮激活态等）
}
```

### 9.3 各设置项的对应关系

| 设置项 | JS 变量 | CSS 属性 | 范围 | 控件 |
|--------|---------|----------|------|------|
| 字体大小 | fontSize | `font-size` | 12-32px | A-/A+ 按钮 + 滑块 |
| 行间距 | lineHeight | `line-height` | 1.2-3.0 | +/- 按钮 + 滑块 |
| 段间距 | paragraphMargin | `--paragraph-margin` | 0-40px | +/- 按钮 + 滑块 |
| 页面宽度 | pageWidth | `max-width` (子元素) | 400-1200px | +/- 按钮 |
| 字体族 | fontFamily | `font-family` | serif/sans/kaiti | 3 个按钮 |
| 阅读主题 | readerTheme | `data-reader-theme` | light/night/sepia | 3 个按钮 |
| 显示插图 | showImages | `display` | true/false | 开关 |

### 9.4 CSS 变量联动

段间距通过 CSS 变量传递，在 `reader.css` 中引用：

```css
.chapter-content, .reader-content p {
  margin-bottom: var(--paragraph-margin, 16px);  /* JS 设置此变量 */
}
```

页面宽度通过 JS 直接设置每个子元素的 `max-width`：

```css
/* CSS 默认值 */
.reader-content > * { max-width: 800px; }
```
```javascript
/* JS 覆盖 */
children[i].style.maxWidth = cfg.pageWidth + 'px';
```

---

## 10. 阅读主题与界面主题

### 10.1 两套主题的分离设计

```
<html data-ui-theme="red-gold" data-reader-theme="light">
     ↑ 界面主题（管框架）        ↑ 阅读主题（管阅读区）
```

| 主题类型 | 属性名 | 影响范围 | 变量前缀 | 选项数 |
|----------|--------|----------|----------|--------|
| 界面主题 | data-ui-theme | 导航栏、卡片、按钮、背景 | `--bg-*`, `--primary`, `--accent` | 4 种 |
| 阅读主题 | data-reader-theme | 阅读区背景、文字、链接 | `--reader-*` | 3 种 |

### 10.2 阅读主题切换

```javascript
window.setReaderTheme = function (t) {
  cfg.readerTheme = t;
  applySettings();    // 应用到 DOM
  saveSettings(cfg);  // 保存到 localStorage
};

// applySettings 中：
document.documentElement.setAttribute('data-reader-theme', cfg.readerTheme);
```

### 10.3 界面主题切换

界面主题的切换逻辑在 `base.html` 内联脚本中，通过点击色点按钮触发，保存到 `localStorage`，页面加载时自动恢复。

---

## 11. 阅读进度保存与恢复

### 11.1 自动保存

用户在阅读区滚动时，停止滚动 500ms 后自动保存进度：

```javascript
content.addEventListener('scroll', function () {
  clearTimeout(scrollTimer);
  scrollTimer = setTimeout(saveProgress, 500);  // 节流：500ms 防抖
});

function saveProgress() {
  var scrollPos = content.scrollTop;
  var progress = Math.round((scrollPos / (content.scrollHeight - content.clientHeight)) * 100);
  // 更新进度条 UI
  progressFill.style.width = progress + '%';
  // 发送到后端保存
  fetch('/api/books/' + bookId + '/progress', {
    method: 'POST',
    body: JSON.stringify({ chapter_id: currentChapterId, scroll_position: scrollPos })
  });
}
```

### 11.2 进度恢复

进入阅读页时，后端将上次进度注入模板：

```python
# app.py
progress = {'chapter_id': pr['chapter_id'], 'scroll_position': pr['scroll_position']}
return render_template('reader.html', ..., progress=progress)
```

```javascript
// reader.html 中注入
var READER_CONFIG = {
  progress: {{ progress|tojson|safe }}
};

// reader.js 初始化时恢复
if (READER_CONFIG.progress) {
  setTimeout(function () {
    content.scrollTop = READER_CONFIG.progress.scroll_position || 0;
  }, 300);  // 延迟 300ms 等待内容渲染完成
}
```

---

## 12. 响应式设计

`reader.css` 定义了 5 个断点，适配从手机到大屏的所有设备：

| 断点 | 适配设备 | 布局变化 |
|------|----------|----------|
| > 1200px | 桌面 | 三栏完整显示（260px + 1fr + 240px）|
| ≤ 1200px | 中屏 | 收窄侧栏（220px + 1fr + 220px）|
| ≤ 1024px | 平板 | 右栏变浮动抽屉，默认折叠 |
| ≤ 768px | 小平板 | 左栏变浮动抽屉，默认隐藏 |
| ≤ 600px | 手机 | 单栏，隐藏标题文字，导航按钮纵向排列 |

```css
/* 示例：平板适配 */
@media (max-width: 1024px) {
  .reader-container { grid-template-columns: 240px 1fr 0; }
  .sidebar-settings {
    position: absolute;
    right: 0;
    transform: translateX(100%);  /* 默认隐藏在屏幕外 */
  }
  .sidebar-settings:not(.collapsed) { transform: translateX(0); }
}
```

JS 也会根据屏幕宽度自动折叠侧栏：

```javascript
if (window.innerWidth <= 768) {
  document.getElementById('sidebarTOC').classList.add('collapsed');
}
if (window.innerWidth <= 1024 && window.innerWidth > 768) {
  document.getElementById('sidebarSettings').classList.add('collapsed');
}
```

---

## 13. 扩展指南

### 13.1 添加新的 API 接口

```python
# app.py 中添加
@app.route('/api/books/<int:book_id>/chapters', methods=['GET'])
def api_book_chapters(book_id):
    conn = get_db()
    chapters = conn.execute('SELECT * FROM chapters WHERE book_id=? ORDER BY order_index', (book_id,)).fetchall()
    conn.close()
    return jsonify([dict(ch) for ch in chapters])
```

### 13.2 添加新的阅读设置项

1. **定义默认值**（reader.js）：

```javascript
var DEFAULTS = {
  // ... 已有设置
  letterSpacing: 0,  // 新增：字间距
};
```

2. **添加 UI 控件**（reader.html）：

```html
<div class="setting-row">
  <label>字间距</label>
  <div class="setting-control">
    <button class="ctrl-btn" onclick="changeLetterSpacing(-1)">-</button>
    <span class="ctrl-value" id="letterSpacingValue">0</span>
    <button class="ctrl-btn" onclick="changeLetterSpacing(1)">+</button>
  </div>
</div>
```

3. **实现设置函数**（reader.js）：

```javascript
window.setLetterSpacing = function (val) {
  cfg.letterSpacing = clamp(parseInt(val, 10), -2, 10);
  applySettings(); saveSettings(cfg);
};
window.changeLetterSpacing = function (d) { setLetterSpacing(cfg.letterSpacing + d); };
```

4. **在 applySettings 中应用**（reader.js）：

```javascript
function applySettings() {
  // ...
  content.style.letterSpacing = cfg.letterSpacing + 'px';
  document.getElementById('letterSpacingValue').textContent = cfg.letterSpacing;
}
```

### 13.3 添加新的界面主题

1. **定义 CSS 变量**（themes.css）：

```css
[data-ui-theme="green-dark"] {
  --bg-base: #0a1a0a;
  --primary: #2E7D32;
  --accent: #FFC107;
  --accent-bright: #FFD54F;
  --text-main: #ffffff;
  --border: rgba(46, 125, 50, 0.6);
  /* ... 其他变量 */
}
```

2. **添加切换按钮**（base.html）：

```html
<button class="theme-dot theme-dot-green-dark"
        data-ui-theme="green-dark"
        title="绿黑主题"></button>
```

3. **添加按钮样式**（themes.css）：

```css
.theme-dot-green-dark { background: linear-gradient(135deg, #0a1a0a, #2E7D32); }
```

### 13.4 添加新的数据库字段

```python
# 1. 修改 init_db() 中的建表语句
c.execute('CREATE TABLE IF NOT EXISTS books (..., tags TEXT)')

# 2. 对于已有数据库，手动 ALTER TABLE
# sqlite3 epub_reader.db
# ALTER TABLE books ADD COLUMN tags TEXT;

# 3. 在解析和查询时使用新字段
```

---

## 14. 编码注意事项

### 14.1 文件编码

- **所有源文件必须使用 UTF-8 编码**
- `app.py` 中有 `ensure_utf8_files()` 函数会在启动时自动检测并转换非 UTF-8 文件
- HTML 模板头部必须声明 `<meta charset="UTF-8">`
- Flask 配置 `app.jinja_env.charset = 'utf-8'`

### 14.2 EPUB 内容编码

EPUB 内部的 XHTML 文件可能是各种编码，解析时统一处理：

```python
raw = source_item.get_content()
if isinstance(raw, bytes):
    raw = raw.decode('utf-8', errors='ignore')  # 容错处理
```

### 14.3 Windows 开发提示

- `.bat` 脚本使用 GBK 编码（为了中文正确显示）
- Python 文件使用 UTF-8 编码
- 在 Windows 上编辑文件时注意编辑器的编码设置

---

## 附录：关键文件速查

| 文件 | 行数 | 核心职责 |
|------|------|----------|
| `app.py` | ~490 | Flask 路由、EPUB 解析、数据库操作、API 接口 |
| `reader.js` | ~320 | 目录渲染、章节加载、排版设置、进度保存 |
| `shelf.js` | ~200 | 上传、导入、扫描、多选删除 |
| `reader.css` | ~520 | 三栏布局、排版样式、响应式适配 |
| `themes.css` | ~275 | 界面主题 + 阅读主题变量定义 |
| `shelf.css` | ~250 | 书架网格、卡片、批量工具栏样式 |
| `reader.html` | ~170 | 阅读页三栏 HTML 结构 |
| `shelf.html` | ~85 | 书架页 HTML 结构 |
| `base.html` | ~55 | 基础模板（导航 + 主题切换）|

---

> ? 本文档随项目迭代持续更新。如有疑问，请先阅读源码注释，每个文件头部都有功能说明。
