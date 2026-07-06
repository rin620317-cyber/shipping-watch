# 世界発送可否マップ — shipping watch

eBayでカメラ・時計を海外へ発送する事業者向けに、**「いまどの国に送れて、どこが紛争・災害・制裁で止まっているか」** を世界地図で一望できるツールです。

## 🌐 公開デモ（リンクを開くだけ）
https://rin620317-cyber.github.io/shipping-watch/

- 🌑 ダークな世界地図に、日本から各国へ**光が流れる発送ルート**
- 🔴 引受停止 / 🟠 遅延・条件付 / 🟢 発送可能 を色分け（**日本郵便の公式「国・地域別の差出可否」を自動取得**）
- 🖱 国にカーソル／タップで**国名・状態**、クリックで **キャリア別内訳（日本郵便/FedEx/DHL/UPS/eBay）** と **関税・VAT・免税枠・中古品可否** を表示
- 🔍 国名検索、📱 スマホ対応

> ⚠️ データは参考値です。日本郵便の停止情報は自動取得（要再確認）、関税・VAT等は各国税関の最新情報で必ず確認してください。中古品の輸入が制限・禁止の国（ブラジル/ベトナム/インドネシア/インド/南アフリカ/トルコ/アルゼンチン等）に注意。

## 仕組み
- 地図: [deck.gl](https://deck.gl/)（GeoJsonLayer + ArcLayer + TripsLayer）
- データ生成: `sources/japanpost.py`（日本郵便ページを解析）＋ `data/*.json`
- ローカル実行: `python app.py` → http://127.0.0.1:5080/ （Flask）
- 公開用静的版: `python build_static.py` → `docs/`（GitHub Pages）

## ローカルで動かす
```
pip install -r requirements.txt
python sources/japanpost.py   # 最新の停止国データを取得
python build_static.py        # docs/ を更新（任意）
python app.py                 # http://127.0.0.1:5080/
```
