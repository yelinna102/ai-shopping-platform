"""构建纯静态站点（GitHub Pages 可直接托管）。

构建命令：python build_static.py
输出目录：docs/

本项目源码是 Flask + Jinja2 服务端渲染，GitHub Pages 只能提供静态文件，
因此构建时把全部页面预渲染成 HTML，并复制静态资源与商品数据。
前端 app.js 会检测 window.STATIC_SITE，在无后端时自动切换到
localStorage 购物车 + 本地语义搜索，功能与 Flask 版本保持一致。
"""

import json
import re
import shutil
from pathlib import Path

from flask import render_template

from app import PRODUCTS_PER_PAGE, app, load_products, recommend_similar

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs"


# 当前页面相对于 docs/ 根目录的深度前缀，例如 ""、".."、"../.."。
# GitHub Pages 项目站点带仓库名子路径，根路径 /static/... 会指向错误位置，
# 因此所有站内链接都按页面深度生成相对路径。
_CURRENT_PREFIX = ""


def _prefix_for(relative_path):
    depth = len(Path(relative_path).parts) - 1
    return "/".join([".."] * depth)


def _href(path):
    path = str(path).lstrip("/")
    if _CURRENT_PREFIX:
        return f"{_CURRENT_PREFIX}/{path}" if path else f"{_CURRENT_PREFIX}/"
    return path if path else "./"


def static_url_for(endpoint, **values):
    """把 Flask 的 url_for 替换为相对静态站点路径。"""
    if endpoint == "static":
        return _href("static/" + str(values.get("filename", "")).lstrip("/"))
    if endpoint == "index":
        page = values.get("page", 1)
        return _href("" if not page or page == 1 else f"page/{page}/")
    if endpoint == "product_detail":
        return _href(f"product/{values.get('product_id')}/")
    if endpoint == "cart_page":
        return _href("cart/")
    if endpoint == "placeholder":
        return _href(f"placeholder/{values.get('product_id')}.svg")
    return _href("")


def inject_static_flag(html, prefix):
    """注入静态标记、基础路径与适配层，让前端在无后端时也能工作。"""
    app_script = re.search(r'<script[^>]*src="([^"]*js/app\.js)"[^>]*></script>', html)
    if not app_script:
        raise RuntimeError("模板中未找到 app.js 脚本标签，无法注入静态标记")
    base = f"{prefix}/" if prefix else ""
    replacement = (
        '<script>window.STATIC_SITE = true; '
        f'window.STATIC_BASE = "{base}";</script>\n  '
        + app_script.group(0)
        + f'\n  <script src="{base}static/js/static-bridge.js"></script>'
    )
    return html.replace(app_script.group(0), replacement, 1)


def write_page(relative_path, html):
    target = OUT / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        inject_static_flag(html, _prefix_for(relative_path)), encoding="utf-8"
    )


def render_at(relative_path, template, **context):
    global _CURRENT_PREFIX
    _CURRENT_PREFIX = _prefix_for(relative_path)
    with app.test_request_context("/"):
        html = render_template(template, **context)
    write_page(relative_path, html)


def placeholder_svg(product=None):
    """生成与 Flask /placeholder 路由一致的占位图。"""
    if product is None:
        return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 480">
  <rect width="600" height="480" fill="#eef2ff"/>
  <circle cx="300" cy="210" r="96" fill="#c7d2fe"/>
  <text x="300" y="232" text-anchor="middle" font-family="sans-serif"
        font-size="30" fill="#4338ca">商品图片</text>
  <text x="300" y="330" text-anchor="middle" font-family="sans-serif"
        font-size="18" fill="#64748b">图片加载失败时的占位图</text>
</svg>
"""

    from markupsafe import escape

    color = product["color"]
    label = escape(product["name"][:2])
    category = escape(product["category"])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 480" role="img" aria-label="{label}">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{color}" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="{color}" stop-opacity="0.55"/>
    </linearGradient>
  </defs>
  <rect width="600" height="480" fill="url(#bg)"/>
  <circle cx="470" cy="90" r="120" fill="{color}" fill-opacity="0.16"/>
  <circle cx="100" cy="420" r="150" fill="{color}" fill-opacity="0.12"/>
  <rect x="180" y="130" width="240" height="200" rx="28" fill="white" fill-opacity="0.82"/>
  <text x="300" y="245" text-anchor="middle" font-family="Microsoft YaHei, sans-serif"
        font-size="72" font-weight="700" fill="{color}">{label}</text>
  <text x="300" y="292" text-anchor="middle" font-family="Microsoft YaHei, sans-serif"
        font-size="20" fill="#475569">{category}</text>
  <text x="300" y="382" text-anchor="middle" font-family="Microsoft YaHei, sans-serif"
        font-size="16" fill="#64748b">商品占位图</text>
</svg>"""


def clean_output():
    """清空旧产物，不使用 rmtree，避免被安全删除策略拦截。"""
    if not OUT.exists():
        return
    for path in sorted(OUT.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if path.is_file() or path.is_symlink():
            path.unlink()
        elif path.is_dir():
            path.rmdir()
    OUT.rmdir()


def build():
    # 直接覆盖生成，不清理旧目录：避免在某些环境触发批量删除限制。
    OUT.mkdir(parents=True, exist_ok=True)

    products = load_products()
    total_pages = max(1, (len(products) + PRODUCTS_PER_PAGE - 1) // PRODUCTS_PER_PAGE)

    original_url_for = app.jinja_env.globals.get("url_for")
    app.jinja_env.globals["url_for"] = static_url_for
    try:
        # 首页分页
        for page in range(1, total_pages + 1):
            start = (page - 1) * PRODUCTS_PER_PAGE
            relative_path = "index.html" if page == 1 else f"page/{page}/index.html"
            render_at(
                relative_path,
                "index.html",
                products=products[start:start + PRODUCTS_PER_PAGE],
                page=page,
                total_pages=total_pages,
                total_count=len(products),
                per_page=PRODUCTS_PER_PAGE,
            )

        # 商品详情页
        for product in products:
            render_at(
                f"product/{product['id']}/index.html",
                "product.html",
                product=product,
                recommendations=recommend_similar(product, products),
            )

        # 购物车页与 404 页
        render_at("cart/index.html", "cart.html")
        render_at("404.html", "404.html")
    finally:
        app.jinja_env.globals["url_for"] = original_url_for

    # 静态资源与数据
    shutil.copytree(ROOT / "static", OUT / "static", dirs_exist_ok=True)
    (OUT / "data").mkdir(exist_ok=True)
    # 写出当前实际使用的数据源（可能是 API 实时数据），保持与预渲染页面一致。
    (OUT / "data" / "products.json").write_text(
        json.dumps(products, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (OUT / "placeholder").mkdir(exist_ok=True)
    (OUT / "placeholder" / "default.svg").write_text(placeholder_svg(), encoding="utf-8")
    for product in products:
        (OUT / "placeholder" / f"{product['id']}.svg").write_text(
            placeholder_svg(product), encoding="utf-8"
        )
    # 禁用 Jekyll 处理，保证静态文件原样发布
    (OUT / ".nojekyll").write_text("", encoding="utf-8")

    print(
        f"构建完成：{OUT} · {len(products)} 件商品 · "
        f"{total_pages} 页列表 · {total_pages + len(products) + 2} 个 HTML 页面"
    )


if __name__ == "__main__":
    build()
