# -*- coding: utf-8 -*-
"""
EPUB Reader v2  ——  Flask + ebooklib 全栈电子书阅读器
功能：书架管理 / 文件夹导入 / 单本上传 / 三栏式阅读 / 多主题切换
"""
import os
import re
import sqlite3
import unicodedata
from flask import (Flask, render_template, jsonify, request,
                   send_from_directory, abort, redirect, url_for)
from ebooklib import epub
from lxml import etree

# ====================== 路径与全局配置 ======================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, 'uploads')          # 用户上传 / 导入的 epub 存放目录
IMAGE_DIR = os.path.join(BASE_DIR, 'static', 'images')  # 解析后的图片存放目录
DB_PATH = os.path.join(BASE_DIR, 'epub_reader.db')

app = Flask(__name__, template_folder='templates', static_folder='static')
app.jinja_env.charset = 'utf-8'
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 单文件上传上限 100MB

# 命名空间（用于解析 epub 的 ncx / opf）
NS = {'content': 'http://purl.org/rss/1999/content/encoded',
      'xhtml': 'http://www.w3.org/1999/xhtml',
      'epub': 'http://www.idpf.org/2007/opf',
      'dc': 'http://purl.org/dc/elements/1.1/',
      'ncx': 'http://www.daisy.org/z3986/2005/ncx/'}


# ====================== 数据库 ======================
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT UNIQUE NOT NULL,
        title TEXT, author TEXT, description TEXT,
        cover TEXT,
        chapter_count INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    c.execute('''CREATE TABLE IF NOT EXISTS chapters (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        book_id INTEGER, level INTEGER DEFAULT 1,
        title TEXT, order_index INTEGER,
        content_html TEXT, source_path TEXT,
        FOREIGN KEY (book_id) REFERENCES books(id))''')
    c.execute('''CREATE TABLE IF NOT EXISTS images (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        book_id INTEGER, chapter_id INTEGER,
        image_path TEXT, alt_text TEXT,
        FOREIGN KEY (book_id) REFERENCES books(id))''')
    c.execute('''CREATE TABLE IF NOT EXISTS reading_progress (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        book_id INTEGER, chapter_id INTEGER,
        scroll_position INTEGER DEFAULT 0,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (book_id) REFERENCES books(id))''')
    conn.commit()
    conn.close()


# ====================== EPUB 解析工具 ======================
def sanitize_filename(name):
    """把任意文件名清理成安全的 ascii 文件名，避免中文/特殊字符引发问题。"""
    name = unicodedata.normalize('NFKC', name)
    name = re.sub(r'[\\/:*?"<>|]', '_', name)
    # 限制长度，保留扩展名
    base, ext = os.path.splitext(name)
    if len(base) > 60:
        base = base[:60]
    return base + ext


def clean_html(html_content, image_map=None):
    """清理 epub 内的 xhtml，去掉脚本/样式，并将 body 转为 div。
    同时修正图片路径：处理 src / xlink:href 中的相对路径前缀（../ ./ 等）。"""
    if not html_content:
        return ''
    html_content = re.sub(r'<style[^>]*>.*?</style>', '', html_content, flags=re.DOTALL | re.IGNORECASE)
    html_content = re.sub(r'<script[^>]*>.*?</script>', '', html_content, flags=re.DOTALL | re.IGNORECASE)
    html_content = re.sub(r'<link[^>]*/?>', '', html_content)
    html_content = re.sub(r'<meta[^>]*/?>', '', html_content)
    html_content = re.sub(r'<title[^>]*>.*?</title>', '', html_content, flags=re.DOTALL | re.IGNORECASE)
    html_content = re.sub(r'<body[^>]*>', '<div class="chapter-content">', html_content, flags=re.IGNORECASE)
    html_content = html_content.replace('</body>', '</div>')
    if image_map:
        # 第一步：用完整路径替换（先长后短，避免子串冲突）
        for old_src, new_src in sorted(image_map.items(), key=lambda x: -len(x[0])):
            html_content = html_content.replace(old_src, new_src)
        # 第二步：清理替换后残留的相对路径前缀
        # 例如 "../static/images/..." → "/static/images/..."
        html_content = re.sub(r'(?:\.\./|\./)+(?=/static/images/)', '', html_content)
    return html_content


def parse_epub_nav(book):
    """解析 epub 目录（toc + ncx），返回 [{level,title,href}, ...]"""
    nav_items = []
    try:
        for item in book.toc:
            if hasattr(item, 'href') and hasattr(item, 'title'):
                nav_items.append({'level': 1, 'title': str(item.title), 'href': str(item.href)})
            elif hasattr(item, 'children'):
                for child in item.children:
                    if hasattr(child, 'href') and hasattr(child, 'title'):
                        nav_items.append({'level': 2, 'title': str(child.title), 'href': str(child.href)})
    except Exception as e:
        print('Nav parse error:', e)
    try:
        for item in book.get_items_of_type('ncx'):
            root = etree.fromstring(item.get_content())
            for np in root.findall('.//ncx:navPoint', NS):
                nl = np.find('ncx:navLabel/ncx:text', NS)
                cs = np.find('ncx:content', NS)
                if nl is not None and cs is not None:
                    nav_items.append({'title': nl.text or '', 'href': cs.get('src', ''), 'level': 1})
    except Exception:
        pass
    return nav_items


def import_epub_file(filepath, filename=None):
    """导入单个 epub 文件到数据库。filename 为数据库存储名（唯一）。"""
    if not os.path.exists(filepath):
        return None
    if filename is None:
        filename = os.path.basename(filepath)
    conn = get_db()
    c = conn.cursor()
    existing = c.execute('SELECT id FROM books WHERE filename = ?', (filename,)).fetchone()
    if existing:
        book_id = existing['id']
        c.execute('DELETE FROM chapters WHERE book_id = ?', (book_id,))
        c.execute('DELETE FROM images WHERE book_id = ?', (book_id,))
    try:
        book = epub.read_epub(filepath)
        title = book.get_metadata('DC', 'title')
        book_title = title[0][0] if title else filename.replace('.epub', '')
        author_meta = book.get_metadata('DC', 'creator')
        author = author_meta[0][0] if author_meta else ''
        desc_meta = book.get_metadata('DC', 'description')
        description = desc_meta[0][0] if desc_meta else ''

        # 提取封面
        cover_path = ''
        try:
            cover_item = book.get_item_with_id('cover') or book.get_item_with_property('cover-image')
            if cover_item:
                img_dir = os.path.join(IMAGE_DIR, str(0))  # 临时
        except Exception:
            pass

        if existing:
            c.execute('UPDATE books SET title=?, author=?, description=? WHERE id=?',
                      (book_title, author, description, book_id))
        else:
            c.execute('INSERT INTO books (filename, title, author, description) VALUES (?,?,?,?)',
                      (filename, book_title, author, description))
            book_id = c.lastrowid

        # 导出图片
        img_items = [it for it in book.get_items() if it.get_type() == 1]
        img_dir = os.path.join(IMAGE_DIR, str(book_id))
        os.makedirs(img_dir, exist_ok=True)
        image_map = {}
        cover_path = ''
        for idx, item in enumerate(img_items):
            try:
                img_data = item.get_content()
                img_name = item.get_name()
                ext = os.path.splitext(img_name)[1].lower()
                if ext not in ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg']:
                    ext = '.png'
                img_filename = f'{idx}{ext}'
                img_path = os.path.join(img_dir, img_filename)
                with open(img_path, 'wb') as f:
                    f.write(img_data)
                rel_path = f'/static/images/{book_id}/{img_filename}'
                image_map[img_name] = rel_path
                image_map[os.path.basename(img_name)] = rel_path
                # 第一张图片作为封面
                if not cover_path:
                    cover_path = rel_path
            except Exception as e:
                print('Img save error:', e)
        if cover_path:
            c.execute('UPDATE books SET cover=? WHERE id=?', (cover_path, book_id))

        # 解析章节
        xhtml_items = [it for it in book.get_items() if it.get_type() == 9]
        content_dict = {it.get_name(): it for it in xhtml_items}
        nav_items = parse_epub_nav(book)
        chapter_count = 0
        if nav_items:
            for idx, nav in enumerate(nav_items):
                href = nav.get('href', '')
                ch_title = nav.get('title', f'第{idx + 1}节')
                level = nav.get('level', 1)
                source_item = None
                for nm, it in content_dict.items():
                    if href and (nm == href or os.path.basename(nm) == os.path.basename(href)):
                        source_item = it
                        break
                if not source_item:
                    for nm, it in content_dict.items():
                        if href and os.path.basename(nm) in href:
                            source_item = it
                            break
                if source_item:
                    raw = source_item.get_content()
                    if isinstance(raw, bytes):
                        raw = raw.decode('utf-8', errors='ignore')
                    ch = clean_html(raw, image_map)
                    c.execute('INSERT INTO chapters (book_id, level, title, order_index, content_html, source_path) VALUES (?,?,?,?,?,?)',
                              (book_id, level, ch_title, idx, ch, source_item.get_name()))
                    chapter_count += 1
                else:
                    c.execute('INSERT INTO chapters (book_id, level, title, order_index, content_html) VALUES (?,?,?,?,?)',
                              (book_id, level, ch_title, idx, ''))
                    chapter_count += 1
        else:
            order = 0
            for item in xhtml_items:
                raw = item.get_content()
                if isinstance(raw, bytes):
                    raw = raw.decode('utf-8', errors='ignore')
                ch = clean_html(raw, image_map)
                c.execute('INSERT INTO chapters (book_id, level, title, order_index, content_html, source_path) VALUES (?,?,?,?,?,?)',
                          (book_id, 1, item.get_name().replace('.xhtml', '').replace('.html', ''), order, ch, item.get_name()))
                order += 1
                chapter_count += 1

        # 关联章节图片（去重：同一章节同一图片只关联一次）
        chapters = c.execute('SELECT id, content_html FROM chapters WHERE book_id=? ORDER BY order_index', (book_id,)).fetchall()
        for ch in chapters:
            seen_paths = set()
            for orig_path, new_path in image_map.items():
                if new_path in (ch['content_html'] or '') and new_path not in seen_paths:
                    seen_paths.add(new_path)
                    c.execute('INSERT INTO images (book_id, chapter_id, image_path) VALUES (?,?,?)',
                              (book_id, ch['id'], new_path))

        c.execute('UPDATE books SET chapter_count=? WHERE id=?', (chapter_count, book_id))
        conn.commit()
        print(f'Imported: {book_title} ({filename}) - {chapter_count} ch')
        return book_id
    except Exception as e:
        print(f'Error importing {filename}:', e)
        import traceback
        traceback.print_exc()
        conn.rollback()
        return None
    finally:
        conn.close()


def scan_uploads():
    """扫描 uploads 目录，导入所有尚未导入的 epub。"""
    if not os.path.exists(UPLOAD_DIR):
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        return 0
    count = 0
    for f in sorted(os.listdir(UPLOAD_DIR)):
        if f.lower().endswith('.epub'):
            conn = get_db()
            existing = conn.execute('SELECT id FROM books WHERE filename = ?', (f,)).fetchone()
            conn.close()
            if not existing:
                if import_epub_file(os.path.join(UPLOAD_DIR, f), f):
                    count += 1
    return count


def build_toc_tree(book_id):
    conn = get_db()
    chapters = conn.execute('SELECT * FROM chapters WHERE book_id=? ORDER BY order_index', (book_id,)).fetchall()
    conn.close()
    return [{'id': ch['id'], 'level': ch['level'], 'title': ch['title'],
             'order_index': ch['order_index'], 'has_content': bool(ch['content_html'])} for ch in chapters]


# ====================== 路由：页面 ======================
@app.route('/')
def shelf():
    """书架页（首页）：展示所有书籍。"""
    conn = get_db()
    books = conn.execute('SELECT * FROM books ORDER BY id').fetchall()
    conn.close()
    return render_template('shelf.html', books=books)


@app.route('/read/<int:book_id>')
def read(book_id):
    """阅读页：进入指定书籍的阅读界面。"""
    conn = get_db()
    book = conn.execute('SELECT * FROM books WHERE id=?', (book_id,)).fetchone()
    if not book:
        conn.close()
        abort(404)
    toc = build_toc_tree(book_id)
    first_chapter_id = toc[0]['id'] if toc else None
    progress = None
    if first_chapter_id:
        pr = conn.execute('SELECT chapter_id, scroll_position FROM reading_progress WHERE book_id=? ORDER BY updated_at DESC LIMIT 1', (book_id,)).fetchone()
        if pr:
            progress = {'chapter_id': pr['chapter_id'], 'scroll_position': pr['scroll_position']}
    conn.close()
    return render_template('reader.html', book=book, toc=toc,
                           current_chapter_id=first_chapter_id, progress=progress)


# ====================== 路由：API ======================
@app.route('/api/books')
def api_books():
    conn = get_db()
    books = conn.execute('SELECT id, filename, title, author, description, cover, chapter_count FROM books ORDER BY id').fetchall()
    result = [dict(b) for b in books]
    conn.close()
    return jsonify(result)


@app.route('/api/books/<int:book_id>/toc')
def api_toc(book_id):
    return jsonify(build_toc_tree(book_id))


@app.route('/api/chapters/<int:chapter_id>')
def api_chapter(chapter_id):
    conn = get_db()
    chapter = conn.execute('SELECT * FROM chapters WHERE id=?', (chapter_id,)).fetchone()
    if not chapter:
        conn.close()
        abort(404)
    images = conn.execute('SELECT DISTINCT image_path, alt_text FROM images WHERE chapter_id=?',
                          (chapter_id,)).fetchall()
    chapters = conn.execute('SELECT id, title, order_index FROM chapters WHERE book_id=? ORDER BY order_index', (chapter['book_id'],)).fetchall()
    current_idx = None
    for i, ch in enumerate(chapters):
        if ch['id'] == chapter_id:
            current_idx = i
            break
    prev_id = chapters[current_idx - 1]['id'] if current_idx and current_idx > 0 else None
    next_id = chapters[current_idx + 1]['id'] if current_idx is not None and current_idx + 1 < len(chapters) else None
    result = {'id': chapter['id'], 'title': chapter['title'], 'level': chapter['level'],
              'content': chapter['content_html'],
              'images': [{'path': img['image_path'], 'alt': img['alt_text']} for img in images],
              'prev_id': prev_id, 'next_id': next_id}
    conn.close()
    return jsonify(result)


@app.route('/api/books/<int:book_id>/progress', methods=['GET', 'POST'])
def api_progress(book_id):
    conn = get_db()
    if request.method == 'POST':
        data = request.get_json()
        chapter_id = data.get('chapter_id')
        scroll_position = data.get('scroll_position', 0)
        existing = conn.execute('SELECT id FROM reading_progress WHERE book_id=?', (book_id,)).fetchone()
        if existing:
            conn.execute('UPDATE reading_progress SET chapter_id=?, scroll_position=?, updated_at=CURRENT_TIMESTAMP WHERE book_id=?',
                         (chapter_id, scroll_position, book_id))
        else:
            conn.execute('INSERT INTO reading_progress (book_id, chapter_id, scroll_position) VALUES (?,?,?)',
                         (book_id, chapter_id, scroll_position))
        conn.commit()
        conn.close()
        return jsonify({'status': 'ok'})
    else:
        progress = conn.execute('SELECT * FROM reading_progress WHERE book_id=? ORDER BY updated_at DESC LIMIT 1', (book_id,)).fetchone()
        conn.close()
        if progress:
            return jsonify({'chapter_id': progress['chapter_id'], 'scroll_position': progress['scroll_position']})
        return jsonify({'chapter_id': None, 'scroll_position': 0})


@app.route('/api/upload', methods=['POST'])
def api_upload():
    """上传单本 epub 文件。"""
    if 'file' not in request.files:
        return jsonify({'status': 'error', 'message': '未收到文件'}), 400
    file = request.files['file']
    if not file.filename or not file.filename.lower().endswith('.epub'):
        return jsonify({'status': 'error', 'message': '请上传 .epub 文件'}), 400
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    safe_name = sanitize_filename(file.filename)
    # 避免重名覆盖：若已存在则加序号
    dest = os.path.join(UPLOAD_DIR, safe_name)
    if os.path.exists(dest):
        base, ext = os.path.splitext(safe_name)
        i = 1
        while os.path.exists(os.path.join(UPLOAD_DIR, f'{base}_{i}{ext}')):
            i += 1
        safe_name = f'{base}_{i}{ext}'
        dest = os.path.join(UPLOAD_DIR, safe_name)
    file.save(dest)
    book_id = import_epub_file(dest, safe_name)
    if book_id:
        return jsonify({'status': 'ok', 'book_id': book_id, 'filename': safe_name})
    return jsonify({'status': 'error', 'message': '解析失败'}), 500


@app.route('/api/import-folder', methods=['POST'])
def api_import_folder():
    """导入指定文件夹内的所有 epub。可通过 JSON 传 path，或默认扫描 uploads。"""
    data = request.get_json(silent=True) or {}
    folder = data.get('path', '').strip()
    if folder:
        if not os.path.isdir(folder):
            return jsonify({'status': 'error', 'message': '文件夹不存在'}), 400
    else:
        folder = UPLOAD_DIR
        os.makedirs(folder, exist_ok=True)
    count = 0
    for f in sorted(os.listdir(folder)):
        if f.lower().endswith('.epub'):
            src = os.path.join(folder, f)
            # 复制到 uploads 目录（若不在其中）
            if os.path.abspath(folder) != os.path.abspath(UPLOAD_DIR):
                safe = sanitize_filename(f)
                dest = os.path.join(UPLOAD_DIR, safe)
                if not os.path.exists(dest):
                    import shutil
                    shutil.copy2(src, dest)
                f = safe
                src = dest
            conn = get_db()
            existing = conn.execute('SELECT id FROM books WHERE filename = ?', (f,)).fetchone()
            conn.close()
            if not existing:
                if import_epub_file(src, f):
                    count += 1
    return jsonify({'status': 'ok', 'imported': count})


@app.route('/api/scan', methods=['POST'])
def api_scan():
    """扫描 uploads 目录并导入新书。"""
    count = scan_uploads()
    return jsonify({'status': 'ok', 'imported': count})


@app.route('/api/books/<int:book_id>', methods=['DELETE'])
def api_delete_book(book_id):
    """删除书籍及其数据。"""
    conn = get_db()
    book = conn.execute('SELECT id FROM books WHERE id=?', (book_id,)).fetchone()
    if not book:
        conn.close()
        return jsonify({'status': 'error', 'message': '书籍不存在'}), 404
    # 删除数据库记录
    conn.execute('DELETE FROM chapters WHERE book_id=?', (book_id,))
    conn.execute('DELETE FROM images WHERE book_id=?', (book_id,))
    conn.execute('DELETE FROM reading_progress WHERE book_id=?', (book_id,))
    # 获取文件名后删除 uploads 源文件
    row = conn.execute('SELECT filename FROM books WHERE id=?', (book_id,)).fetchone()
    conn.execute('DELETE FROM books WHERE id=?', (book_id,))
    conn.commit()
    conn.close()
    # 删除图片目录
    import shutil
    img_dir = os.path.join(IMAGE_DIR, str(book_id))
    if os.path.isdir(img_dir):
        shutil.rmtree(img_dir, ignore_errors=True)
    # 删除 epub 源文件
    if row:
        src = os.path.join(UPLOAD_DIR, row['filename'])
        if os.path.exists(src):
            try:
                os.remove(src)
            except Exception:
                pass
    return jsonify({'status': 'ok'})




@app.route('/api/books/batch-delete', methods=['POST'])
def api_batch_delete_books():
    """批量删除书籍及其关联数据（章节/图片/进度/源文件）。"""
    data = request.get_json(silent=True) or {}
    book_ids = data.get('ids', [])
    if not book_ids:
        return jsonify({'status': 'error', 'message': '未选择书籍'}), 400
    import shutil
    conn = get_db()
    deleted = 0
    for book_id in book_ids:
        row = conn.execute('SELECT filename FROM books WHERE id=?', (book_id,)).fetchone()
        if not row:
            continue
        conn.execute('DELETE FROM chapters WHERE book_id=?', (book_id,))
        conn.execute('DELETE FROM images WHERE book_id=?', (book_id,))
        conn.execute('DELETE FROM reading_progress WHERE book_id=?', (book_id,))
        conn.execute('DELETE FROM books WHERE id=?', (book_id,))
        img_dir = os.path.join(IMAGE_DIR, str(book_id))
        if os.path.isdir(img_dir):
            shutil.rmtree(img_dir, ignore_errors=True)
        src = os.path.join(UPLOAD_DIR, row['filename'])
        if os.path.exists(src):
            try:
                os.remove(src)
            except Exception:
                pass
        deleted += 1
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok', 'deleted': deleted})


@app.route('/static/images/<path:filepath>')
def serve_image(filepath):
    return send_from_directory(IMAGE_DIR, filepath)


# ====================== 启动 ======================
if __name__ == '__main__':
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    os.makedirs(IMAGE_DIR, exist_ok=True)
    init_db()
    print('扫描 uploads 目录...')
    scan_uploads()
    print('启动服务器: http://localhost:8080')
    app.run(debug=True, port=8080, use_reloader=False)
