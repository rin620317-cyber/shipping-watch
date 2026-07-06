# -*- coding: utf-8 -*-
"""
GitHub Pages 用の静的版を docs/ に生成する。
ローカルのFlask版(app.py, templates/index.html)はそのまま。
Flaskの /api/* をJSONファイル参照に、絶対パスを相対パスに書き換えるだけ。
更新時は `python sources/japanpost.py` の後にこれを実行して docs/ を作り直す。
"""
import json
import re
import shutil
from pathlib import Path

BASE = Path(__file__).parent
DOCS = BASE / "docs"
(DOCS / "data").mkdir(parents=True, exist_ok=True)
(DOCS / "static").mkdir(parents=True, exist_ok=True)

# 1) index.html を静的向けに書き換え
html = (BASE / "templates" / "index.html").read_text(encoding="utf-8")
rep = {
    'fetch("/api/geo")': 'fetch("data/countries.geo.json")',
    'fetch("/api/status")': 'fetch("data/status.json")',
    'fetch("/api/routes")': 'fetch("data/routes.json")',
    'fetch("/api/names_ja")': 'fetch("data/names_ja.json")',
    'fetch("/api/tariffs")': 'fetch("data/tariffs.json")',
    'href="/static/': 'href="static/',
    'href="/static/manifest.webmanifest"': 'href="static/manifest.webmanifest"',
}
for a, b in rep.items():
    html = html.replace(a, b)
# Service Worker登録は静的公開(サブパス)では不要なので除去
html = re.sub(r'\n// PWA: Service Worker.*?\n}\n', '\n', html, flags=re.S)
(DOCS / "index.html").write_text(html, encoding="utf-8")

# 2) データJSONをコピー
for name in ["countries.geo.json", "status.json", "routes.json", "names_ja.json", "tariffs.json"]:
    src = BASE / "data" / name
    if src.exists():
        shutil.copy(src, DOCS / "data" / name)

# 3) アイコン等をコピー
for p in (BASE / "static").glob("*"):
    if p.is_file() and p.name != "manifest.webmanifest":
        shutil.copy(p, DOCS / "static" / p.name)

# 4) manifest はサブパス用に相対パス化して生成
manifest = {
    "name": "世界発送可否マップ", "short_name": "発送マップ",
    "description": "eBayカメラ輸出向け・世界の発送可否／関税マップ",
    "start_url": "../", "scope": "../", "display": "standalone",
    "background_color": "#0a0f1e", "theme_color": "#0a0f1e", "lang": "ja",
    "icons": [
        {"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {"src": "icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
}
(DOCS / "static" / "manifest.webmanifest").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

# 5) .nojekyll（GitHub PagesがJekyll処理をスキップ）
(DOCS / ".nojekyll").write_text("", encoding="utf-8")

print("docs/ を生成しました:")
for p in sorted(DOCS.rglob("*")):
    if p.is_file():
        print("  ", p.relative_to(BASE))
