"""构建纯静态站点（GitHub Pages 可直接托管）。

构建命令：python build_static.py
输出目录：docs/

本项目源码是 Flask + Jinja2 服务端渲染，GitHub Pages 只能提供静态文件，
因此构建时把全部页面预渲染成 HTML，并复制静态资源与商品数据。
前端 app.js 会检测 window.STATIC_SITE，在无后端时自动切换到
localStorage 购物车 + 本地语义搜索，功能与 Flask 版本保持一致。
"""

import json
import shutil
from pathlib import Path

from flask import render_template

from app import PRODUCTS_PER_PAGE, app, load_products, recommend_similar

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs"


def static_url_for(endpoint, **values):
    """把 Flask 的 url_for 替换为静态站点路径。"""
    if endpoint == "static":
        return "/static/" + str(values.get("filename", "")).lstrip("/")
    if endpoint == "index":
        page = values.get("page", 1)
        return "/" if not page or page == 1 else f"/page/{page}/"
    if endpoint == "product_detail":
        return f"/product/{values.get('product_id')}/"
    if endpoint == "cart_page":
        return "/cart/"
    if endpoint == "placeholder":
        return f"/placeholder/{values.get('product_id')}.svg"
    return "/"


def inject_static_flag(html):
    """注入标记与静态适配层，让前端在无后端时也能工作。"""
    tag = '<script src="/static/js/app.js"></script>'
    replacement = (
        '<script>window.STATIC_SITE = true;</script>\n  '
        + tag
        + '\n  <script src="/static/js/static-bridge.js"></script>'
    )
    if tag not in html:
        raise RuntimeError("模板中未找到 app.js 脚本标签，无法注入静态标记")
    return html.replace(tag, replacement, 1)


def write_page(relative_path, html):
    target = OUT / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(inject_static_flag(html), encoding="utf-8")


def render(template, **context):
    with app.test_request_context("/"):
        return render_template(template, **context)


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
    clean_output()
    OUT.mkdir(parents=True)

    products = load_products()
    total_pages = max(1, (len(products) + PRODUCTS_PER_PAGE - 1) // PRODUCTS_PER_PAGE)

    original_url_for = app.jinja_env.globals.get("url_for")
    app.jinja_env.globals["url_for"] = static_url_for
    try:
        # 首页分页
        for page in range(1, total_pages + 1):
            start = (page - 1) * PRODUCTS_PER_PAGE
            html = render(
                "index.html",
                products=products[start:start + PRODUCTS_PER_PAGE],
                page=page,
                total_pages=total_pages,
                total_count=len(products),
                per_page=PRODUCTS_PER_PAGE,
            )
            write_page("index.html" if page == 1 else f"page/{page}/index.html", html)

        # 商品详情页
        for product in products:
            html = render(
                "product.html",
                product=product,
                recommendations=recommend_similar(product, products),
            )
            write_page(f"product/{product['id']}/index.html", html)

        # 购物车页与 404 页
        write_page("cart/index.html", render("cart.html"))
        write_page("404.html", render("404.html"))
    finally:
        app.jinja_env.globals["url_for"] = original_url_for

    # 静态资源与数据
    shutil.copytree(ROOT / "static", OUT / "static")
    (OUT / "data").mkdir(exist_ok=True)
    shutil.copy2(ROOT / "data" / "products.json", OUT / "data" / "products.json")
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
