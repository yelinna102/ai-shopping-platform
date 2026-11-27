# AI 驱动的智能导购与商品推荐平台

基础购物网站演示项目，包含 AI 智能导购、智能推荐、分页商品列表、购物车等功能。

商品数据优先通过后端实时调用公开接口 `https://dummyjson.com/products?limit=0` 获取全部 194 件商品，包含真实商品图片、标题、描述和价格；接口不可用时自动回退到 `data/products.json`。DummyJSON 原始价格是美元，后端按固定汇率（默认 1 USD = 7.2 CNY，可通过 `USD_TO_CNY_RATE` 调整）换算为人民币后展示，并保留 `price_usd` 字段。重要字段由后端覆盖为中文，前端 `static/js/app.js` 还带有简单的英文词翻译映射作为兜底。

## 本地运行（Flask 开发版）

```bash
pip install -r requirements.txt
python app.py
```

访问 http://127.0.0.1:5000

## 构建静态站点（GitHub Pages 用）

项目原本是 Flask + Jinja2 服务端渲染，没有前端构建命令。本项目新增了静态构建脚本，将全部页面预渲染为纯静态 HTML：

```bash
python build_static.py
```

产物输出到 `docs/`，包含 10 页商品列表、194 个商品详情页、购物车页、404 页，以及静态资源、商品 JSON 数据和占位图。

首页顶部包含纯 HTML/CSS 手写全宽 Banner 轮播（深色渐变 + Unsplash 高清背景、发光大字与 AI 搜索框），商品卡片带悬停放大与阴影效果。

静态版本通过 `static/js/static-bridge.js` 在无后端环境下提供等价功能：
- 购物车：localStorage 持久化，支持数量修改、移除、清空和总价计算
- AI 智能导购：本地语义规则引擎（关键词提取 + 同义词扩展 + 加权打分）
- 分页与智能推荐：构建时预渲染

## GitHub Pages 发布

将 `docs/` 目录作为 Pages 发布源，或把 `docs/` 内容推送到 `gh-pages` 分支。

## 目录结构

```text
app.py                      Flask 后端
product_service.py          DummyJSON 拉取、缓存、归一化与中文覆盖
ai_service.py               AI 语义搜索与推荐（后端版）
generate_data.py            本地兜底数据生成器
build_static.py             静态站点构建脚本
data/products.json          100 件中文商品数据
templates/                  Jinja2 模板
static/                     CSS 与 JavaScript（含静态适配层）
docs/                       构建产物（GitHub Pages 发布源）
```
