# -*- coding: utf-8 -*-
"""
日本郵便『国・地域別の差出可否』を実ページから取得し status.json を生成する（自動更新）。
FedEx/DHL/UPS の停止状況（data/carriers.json）も統合する。

データ源（公式）:
  https://www.post.japanpost.jp/service/send/oversea/information/overview.html

ページ構造（2026-07時点）:
  li.toggleBox 単位で1国（日本語名版と英語名版が別 li で、中身の表は同一・日本語ラベル）。
  section.dlTable > section(dl_hd="通常郵便物"/"小包郵便物") > dl > div(dt=サービス, dd=記号)。
  記号: ○=差出可 / △=一部差出不可 / ×=差出不可 / −=取扱いなし。
  ※ 国別ガイドの cid は米領等の領土で共有されるため国キーには使わない。国名で直接ISO対応させる。

分類（カメラをEMS/航空で送る事業者視点。通常/小包どちらかで航空が使えれば発送可）:
  - stopped(赤): 通常・小包とも航空が×/−（空路が全く無い）
  - delay(黄) : いずれかの航空が△（米国と米領が該当）／またはクーリエ停止
  - possible(緑): いずれかの航空が○
取得失敗時は _FALLBACK スナップショットを使用。
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

JST = timezone(timedelta(hours=9))

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
URL = "https://www.post.japanpost.jp/service/send/oversea/information/overview.html"

_AIR_RANK = {"○": 3, "〇": 3, "△": 2, "×": 1, "−": 0, "—": 0, "-": 0}

_ALIAS = {  # 英名(正規化) → ISO3（geoの表記ゆれ吸収）
    "russianfederation": "RUS", "unitedstatesofamerica": "USA", "congo": "COG",
    "easttimor": "TLS", "capeverde": "CPV", "gambia": "GMB", "thegambia": "GMB",
    "moldova": "MDA", "republicofmoldova": "MDA", "centralafrica": "CAF",
    "comoros": "COM", "comorosislands": "COM", "eswatini": "SWZ", "swaziland": "SWZ",
    "syria": "SYR", "syrianarabrepublic": "SYR", "laos": "LAO", "brunei": "BRN",
    "northkorea": "PRK", "southkorea": "KOR", "vietnam": "VNM", "tanzania": "TZA",
}


def _norm(s):
    return re.sub(r"[^a-z]", "", (s or "").lower())


def _name2iso():
    geo = json.loads((DATA / "countries.geo.json").read_text(encoding="utf-8"))
    return {_norm(f["properties"]["name"]): f["id"] for f in geo["features"]}


def _jp2iso():
    p = DATA / "names_ja.json"
    ja = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return {v: k for k, v in ja.items()}


def _carriers_dict():
    return {"jp_ems": "要確認", "fedex": "要確認", "dhl": "要確認", "ups": "要確認", "ebay": "要確認"}


def fetch_live():
    r = requests.get(URL, timeout=30, headers={"User-Agent": "Mozilla/5.0 shipping_watch"})
    r.raise_for_status()
    r.encoding = "utf-8"
    html = r.text
    m = re.search(r"(20\d\d)[.\-/](\d{1,2})[.\-/](\d{1,2})", html)
    updated = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else ""
    soup = BeautifulSoup(html, "lxml")
    name2iso = _name2iso()
    jp2iso = _jp2iso()

    air_by_iso = {}      # iso -> [航空記号...]
    susp_by_iso = {}     # iso -> set("小包航空停止"...)
    for li in soup.select("li.toggleBox"):
        head = li.select_one(".toggleHead")
        if not head:
            continue
        name = head.get_text(strip=True)
        if not name or "【" in name:
            continue
        iso = _ALIAS.get(_norm(name)) or name2iso.get(_norm(name)) or jp2iso.get(name)
        if not iso:
            continue
        for sec in li.select("section.dlTable > section"):
            hd = sec.select_one(".dl_hd")
            cat = hd.get_text(strip=True) if hd else ""
            for div in sec.select("dl > div"):
                dt = div.select_one("dt")
                dd = div.select_one("dd")
                if not dt or not dd:
                    continue
                label = dt.get_text(strip=True)
                sym = (dd.get_text(strip=True) or "?")[:1]
                svc = "航空" if "航空" in label else ("SAL" if "SAL" in label else ("船便" if "船便" in label else None))
                if not svc:
                    continue
                if svc == "航空":
                    air_by_iso.setdefault(iso, []).append(sym)
                if sym in ("×", "△"):
                    susp_by_iso.setdefault(iso, set()).add(
                        (cat[:2], svc, "一部" if sym == "△" else "停止"))

    cat_en = {"通常": "Letter", "小包": "Parcel"}
    svc_en = {"航空": "Air", "SAL": "SAL", "船便": "Sea"}
    st_en = {"停止": "suspended", "一部": "partial"}
    countries = {}
    for iso, airs in air_by_iso.items():
        best = max((_AIR_RANK.get(a, 0) for a in airs), default=3)
        if best >= 3:
            continue  # possible → 記録しない
        status = "delay" if best == 2 else "stopped"
        items = sorted(susp_by_iso.get(iso, set()))
        reason = "・".join(f"{c}{s}{t}" for c, s, t in items) or (
            "航空 停止" if status == "stopped" else "一部条件付")
        reason_en = ", ".join(f"{cat_en.get(c, c)} {svc_en.get(s, s)} {st_en.get(t, t)}" for c, s, t in items) or (
            "Air suspended" if status == "stopped" else "Partial / conditional")
        car = _carriers_dict()
        car["jp_ems"] = "停止" if status == "stopped" else "一部・条件付"
        countries[iso] = {"status": status, "reason": reason, "reason_en": reason_en, "carriers": car}
    return countries, updated


def merge_carriers(countries):
    """FedEx/DHL/UPS の停止・制限を各国に反映。未収録国は必要なら新規作成。"""
    p = DATA / "carriers.json"
    if not p.exists():
        return
    cj = json.loads(p.read_text(encoding="utf-8"))["carriers"]
    for name in ("fedex", "dhl", "ups"):
        info = cj.get(name, {})
        for iso in info.get("suspended", []):
            e = countries.setdefault(iso, {
                "status": "delay", "reason": "クーリエ(FedEx/DHL/UPS)停止",
                "reason_en": "Courier (FedEx/DHL/UPS) suspended",
                "carriers": {**_carriers_dict(), "jp_ems": "可（要確認）"}})
            e["carriers"][name] = "停止"
        for iso in info.get("limited", []):
            e = countries.setdefault(iso, {
                "status": "delay", "reason": "クーリエ 制限", "reason_en": "Courier limited",
                "carriers": {**_carriers_dict(), "jp_ems": "可（要確認）"}})
            e["carriers"][name] = "制限"


def _assemble(countries, updated, note, generated_at=""):
    return {
        "meta": {"source": "日本郵便 国・地域別の差出可否", "source_url": URL,
                 "updated": updated, "generated_at": generated_at, "note": note},
        "legend": {"possible": {"label": "発送可能", "color": [45, 212, 191]},
                   "delay": {"label": "遅延・条件付", "color": [245, 158, 11]},
                   "stopped": {"label": "引受停止", "color": [239, 68, 68]}},
        "default_status": "possible",
        "countries": countries,
    }


def build():
    gen = datetime.now(JST).strftime("%Y-%m-%d %H:%M")  # データ取得日時(JST)
    try:
        countries, updated = fetch_live()
        if len(countries) < 10:
            raise RuntimeError(f"取得国数が少なすぎます({len(countries)})")
        merge_carriers(countries)
        note = ("日本郵便 公式『国・地域別の差出可否』を自動取得(" + (updated or "日付不明") +
                "現在)＋FedEx/DHL/UPS停止情報を統合。分類=通常/小包どちらかで航空が使えれば発送可、"
                "両方×なら停止、△は遅延。eBay配送とEMSの品目別可否は別途要確認。個別判断前に原典で再確認を推奨。")
        (DATA / "status.json").write_text(
            json.dumps(_assemble(countries, updated, note, gen), ensure_ascii=False, indent=2), encoding="utf-8")
        st = sum(1 for c in countries.values() if c["status"] == "stopped")
        dl = sum(1 for c in countries.values() if c["status"] == "delay")
        print(f"[live] status.json {len(countries)}国 (stopped={st}, delay={dl}) 更新日={updated}")
        return True
    except Exception as ex:
        print(f"[fallback] live取得失敗: {type(ex).__name__}: {ex}")
        c = dict(_FALLBACK)
        merge_carriers(c)
        (DATA / "status.json").write_text(
            json.dumps(_assemble(c, "2026-06-26", "自動取得失敗のため内蔵スナップショット使用。原典で要確認。", gen),
                       ensure_ascii=False, indent=2), encoding="utf-8")
        return False


def _st(status, reason, ems, reason_en=""):
    return {"status": status, "reason": reason, "reason_en": reason_en,
            "carriers": {**_carriers_dict(), "jp_ems": ems}}


_FALLBACK = {
    "RUS": _st("stopped", "航空 停止", "停止"), "IRN": _st("stopped", "航空 停止", "停止"),
    "SYR": _st("stopped", "航空 停止", "停止"), "CUB": _st("stopped", "航空 停止", "停止"),
    "PRK": _st("stopped", "航空 停止", "停止"),
    "USA": _st("delay", "一部条件付（関税/デミニミス制度変更）", "一部・条件付"),
}


if __name__ == "__main__":
    build()
