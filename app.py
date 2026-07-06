# -*- coding: utf-8 -*-
"""
shipping_watch — 世界発送可否マップ
独立Flaskツール。deck.gl(ダーク+発光アニメ) + ホバー国名 + 検索 + 関税/VAT/中古品可否。

status: 日本郵便『引受停止国・地域』を sources/japanpost.py で data/status.json 化して配信
        （無ければ data/status_seed.json サンプルにフォールバック）。
tariffs: data/tariffs.json（主要20か国の関税/VAT/デミニミス/中古品規制の参考値）。
"""
import json
from pathlib import Path
from flask import Flask, jsonify

BASE = Path(__file__).parent
DATA = BASE / "data"

app = Flask(__name__)


def _load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


@app.route("/")
def index():
    # Jinjaを通さず素のHTMLとして配信（JSのテンプレートリテラルと衝突させない）
    return (BASE / "templates" / "index.html").read_text(encoding="utf-8")


@app.route("/api/geo")
def api_geo():
    return app.response_class(
        (DATA / "countries.geo.json").read_text(encoding="utf-8"),
        mimetype="application/json",
    )


@app.route("/api/status")
def api_status():
    # 実データ(status.json)優先、無ければサンプルにフォールバック
    name = "status.json" if (DATA / "status.json").exists() else "status_seed.json"
    return jsonify(_load(name))


@app.route("/api/routes")
def api_routes():
    return jsonify(_load("routes.json"))


@app.route("/api/names_ja")
def api_names_ja():
    return jsonify(_load("names_ja.json"))


@app.route("/api/tariffs")
def api_tariffs():
    return jsonify(_load("tariffs.json"))


# --- PWA（スマホ/デスクトップにアプリとして追加）---
_SW_JS = """
const CACHE = 'sw-shipping-v2';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil((async () => {
  const keys = await caches.keys();
  await Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)));
  await self.clients.claim();
})()));
function netFirst(req) {
  return fetch(req).then(res => {
    const clone = res.clone();
    caches.open(CACHE).then(c => c.put(req, clone)).catch(() => {});
    return res;
  }).catch(() => caches.match(req));
}
self.addEventListener('fetch', e => {
  const req = e.request;
  const u = new URL(req.url);
  // HTML(ページ)とAPIはネット優先＝常に最新。オフライン時のみキャッシュ
  if (req.mode === 'navigate' || u.pathname === '/' || u.pathname.startsWith('/api/')) {
    e.respondWith(netFirst(req));
    return;
  }
  // アイコン等の静的資産はキャッシュ優先
  e.respondWith(caches.match(req).then(r => r || netFirst(req)));
});
"""


@app.route("/sw.js")
def service_worker():
    # ルート直下で配信しないと scope が / をカバーしない
    return app.response_class(_SW_JS, mimetype="application/javascript")


if __name__ == "__main__":
    # 他ツール: mail_tool=5050 等。5060はChromeがERR_UNSAFE_PORT(SIP)で拒否するため 5080 を使用。
    # host="0.0.0.0" で同一Wi-Fi内のスマホ等からもアクセス可（PCのLAN IP:5080 で開く）。
    app.run(host="0.0.0.0", port=5080, debug=True)
