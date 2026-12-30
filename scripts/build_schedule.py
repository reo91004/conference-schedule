"""논문 DB 자동화에 쓰는 학회 회차 일정(schedule.json)을 만듭니다.

노션 '학회 일정' DB 동기화(Claude 클라우드 예약 작업 'PACL 학회 일정 동기화', 매일 06:43 KST)가 이 파일 하나만 읽습니다.
모든 시각은 한국시간(+09:00)으로 바꿔 둡니다.

출처
- CRYPTO·EUROCRYPT·ASIACRYPT: iacr.json (IACR 공식, fetch_iacr.py가 먼저 갱신)
- TCHES: ches.iacr.org/<연도>/papersubmission.php 의 회차별 일정표
- 그 밖의 학회: ccfddl yml
- ccfddl에 없는 학회(국내 학회 등): extras.json 중 "notion": true 인 항목

시각 규칙
- 제출 마감: 원문 시각·시간대를 그대로 KST로 변환 (IACR은 23:59 AoE)
- Rebuttal 시작: 날짜만 공지되므로 그날 09:00 KST(00:00 UTC)부터로 봄
- Rebuttal 마감: 날짜만 있으면 그날 23:59 AoE
- ccfddl처럼 Rebuttal 마감만 있는 학회는 시작을 마감 7일 전으로 추정하고 estimated=true
"""
import html
import json
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
TZ = {"AoE": -12, "KST": 9, "UTC": 0, "GMT": 0, "PT": -8, "PST": -8, "PDT": -7,
      "ET": -5, "EST": -5, "EDT": -4, "CET": 1, "CEST": 2}
CCFDDL = "https://raw.githubusercontent.com/ccfddl/ccf-deadlines/main/conference/"
# 노션 '학회/저널' 선택지 이름 → ccfddl 경로
OTHERS = {
    "FC": "SC/fc.yml",
    "ACM CCS": "SC/ccs.yml",
    "USENIX Security": "SC/uss.yml",
    "IEEE S&P": "SC/sp.yml",
    "NeurIPS": "AI/nips.yml",
    "ICML": "AI/icml.yml",
    "ICLR": "AI/iclr.yml",
    "CVPR": "AI/cvpr.yml",
    "AAAI": "AI/aaai.yml",
    "PKC": "SC/pkc.yml",
    "FSE": "SC/fse.yml",
    "NDSS": "SC/ndss.yml",
    "EuroS&P": "SC/eurosp.yml",
    "AsiaCCS": "SC/asiaccs.yml",
    "ACNS": "SC/acns.yml",
    "PETS": "SC/pets.yml",
    "ISIT": "CT/isit.yml",
    "MICRO": "DS/micro.yml",
    "HPCA": "DS/hpca.yml",
    "ISCA": "DS/isca.yml",
}
FIELD = {"NeurIPS": "ai", "ICML": "ai", "ICLR": "ai", "CVPR": "ai", "AAAI": "ai",
         "ISIT": "etc", "MICRO": "etc", "HPCA": "etc", "ISCA": "etc"}
TCHES_PATH = "SC/ches.yml"
MON = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "pacl-conference-schedule"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8")


def tz_offset(tz):
    tz = str(tz or "AoE").strip()
    if tz in TZ:
        return TZ[tz]
    m = re.match(r"^(?:UTC|GMT)\s*([+-]\d+(?:\.\d+)?)?$", tz, re.I)
    return float(m.group(1)) if m and m.group(1) else (0 if m else -12)


def kst(day, hm="23:59", tz="AoE"):
    """'YYYY-MM-DD' + 'HH:MM' (현지 tz) → KST ISO 문자열"""
    h, mi = map(int, hm.split(":")[:2])
    d = datetime.strptime(day, "%Y-%m-%d").replace(hour=h, minute=mi)
    d = d.replace(tzinfo=timezone(timedelta(hours=tz_offset(tz))))
    return d.astimezone(KST).isoformat(timespec="minutes")


def iso_from_text(stamp, tz):
    """ccfddl '2026-11-16 23:59:59' → KST ISO"""
    stamp = str(stamp).strip()
    if not re.match(r"^\d{4}-\d{2}-\d{2}", stamp):
        return None
    day, _, t = stamp.partition(" ")
    return kst(day, (t or "23:59")[:5], tz)


def load_skips(path="conferences.json"):
    """conferences.json의 skip을 {ccfddl 경로: 정규식}으로 읽음 (index.html과 같은 규칙)"""
    return {c["path"]: c["skip"] for c in json.load(open(path, encoding="utf-8"))["conferences"] if c.get("skip")}


def minus_days(iso, n):
    return (datetime.fromisoformat(iso) - timedelta(days=n)).replace(hour=9, minute=0).isoformat(timespec="minutes")


def from_iacr(path="iacr.json"):
    out = []
    for c in json.load(open(path, encoding="utf-8"))["conferences"]:
        e = {"name": f'{c["conf"]} {c["year"]}', "venue": c["conf"], "year": c["year"],
             "field": "security", "link": c.get("link", "")}
        if c.get("deadline"):
            e["deadline"] = kst(c["deadline"])
        if c.get("rebuttal_start"):
            e["rebuttal_start"] = kst(c["rebuttal_start"], "00:00", "UTC")
        if c.get("rebuttal_end"):
            e["rebuttal_end"] = kst(c["rebuttal_end"])
        if c.get("notification"):
            e["notification"] = c["notification"]
        if c.get("start"):
            e["event"] = [c["start"], c.get("end") or c["start"]]
        out.append(e)
    return out


def parse_day(text):
    """'15 Sept. 2026' · '14 April 2027' → 'YYYY-MM-DD'"""
    m = re.match(r"(\d{1,2})\s+([A-Za-z]+)\.?\s+(\d{4})", text.strip())
    return f"{m.group(3)}-{MON[m.group(2)[:3].lower()]:02d}-{int(m.group(1)):02d}" if m else None


def from_tches(year):
    page = get(f"https://ches.iacr.org/{year}/papersubmission.php")
    text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page)))
    text = text.replace("-->", " ")
    out = []
    blocks = re.split(r"Schedule for TCHES Volume ", text)[1:]
    for b in blocks:
        vol = re.match(r"(\d{4}/\d)", b)
        if not vol:
            continue
        b = b[:600]
        e = {"name": f"TCHES {vol.group(1)}", "venue": "TCHES", "year": int(vol.group(1)[:4]),
             "field": "security", "link": f"https://ches.iacr.org/{year}/papersubmission.php"}
        m = re.search(r"(\d{1,2}\s+[A-Za-z]+\.?\s+\d{4})\s+Submission", b)
        if m and parse_day(m.group(1)):
            e["deadline"] = kst(parse_day(m.group(1)))
        m = re.search(r"(\d{1,2})\s*[–-]\s*(\d{1,2})\s+([A-Za-z]+)\.?\s+(\d{4})\s+Rebuttal", b)
        if m:
            mon, y = MON[m.group(3)[:3].lower()], m.group(4)
            e["rebuttal_start"] = kst(f"{y}-{mon:02d}-{int(m.group(1)):02d}", "00:00", "UTC")
            e["rebuttal_end"] = kst(f"{y}-{mon:02d}-{int(m.group(2)):02d}")
        m = re.search(r"(\d{1,2}\s+[A-Za-z]+\.?\s+\d{4})\s+Notification", b)
        if m and parse_day(m.group(1)):
            e["notification"] = parse_day(m.group(1))
        if "deadline" in e:
            out.append(e)
    return out


def from_ccfddl(venue, path, yaml, skip=None):
    data = yaml.safe_load(get(CCFDDL + path))
    out = []
    for conf in (data[0] if isinstance(data, list) else data).get("confs", []):
        tz = conf.get("timezone", "AoE")
        tl = [t for t in (conf.get("timeline") or [])
              if not (skip and re.search(skip, str(t.get("comment", "")), re.I))]
        for i, t in enumerate(tl):
            dl = iso_from_text(t.get("deadline", ""), tz)
            if not dl:
                continue
            name = f'{venue} {conf["year"]}' + (f" Cycle {i + 1}" if len(tl) > 1 else "")
            e = {"name": name, "venue": venue, "year": conf["year"], "field": FIELD.get(venue, "security"),
                 "link": conf.get("link", ""), "deadline": dl}
            rb = iso_from_text(t.get("rebuttal_deadline", ""), tz)
            if rb:
                e["rebuttal_end"] = rb
                e["rebuttal_start"] = minus_days(rb, 7)
                e["estimated"] = True
            dec = iso_from_text(t.get("decision_deadline", ""), tz)
            if dec:
                e["notification"] = dec[:10]
            out.append(e)
    return out


def from_extras(path="extras.json"):
    """extras.json에서 "notion": true 인 항목만 회차로 묶음 (회차 이름 = conf, 학회 = 연도 앞부분)"""
    by = {}
    for x in json.load(open(path, encoding="utf-8")).get("events", []):
        if not x.get("notion"):
            continue
        venue, _, year = x["conf"].rpartition(" ")
        y = re.match(r"\d{4}", year)  # 'TCHES 2027/3'처럼 호수가 붙은 회차도 연도만 읽음
        e = by.setdefault(x["conf"], {"name": x["conf"], "venue": x.get("venue") or venue,
                                      "year": int(y.group()) if y else None,
                                      "field": x.get("field", "etc"), "link": x.get("link", "")})
        t, tz = str(x["time"]), x.get("tz", "AoE")
        if x["kind"] == "deadline":
            e["deadline"] = iso_from_text(t, tz) if " " in t else kst(t[:10], "23:59", tz)
        elif x["kind"] == "review":
            e["rebuttal_start"] = kst(t[:10], "00:00", "UTC")
            e["rebuttal_end"] = kst(str(x.get("end") or t)[:10], "23:59", tz)
        elif x["kind"] == "result":
            e["notification"] = t[:10]
        elif x["kind"] == "event":
            e["event"] = [t[:10], str(x.get("end") or t)[:10]]
    return list(by.values())


def main(path="schedule.json"):
    import yaml  # PyYAML
    items, errors, skips = from_iacr(), [], load_skips()
    this = date.today().year
    for y in (this, this + 1):
        try:
            skip = skips.get(TCHES_PATH)
            items += [e for e in from_tches(y) if not (skip and re.search(skip, e["name"], re.I))]
        except Exception as ex:
            errors.append(f"TCHES {y}: {ex}")
    for venue, p in OTHERS.items():
        try:
            items += from_ccfddl(venue, p, yaml, skips.get(p))
        except Exception as ex:
            errors.append(f"{venue}: {ex}")
    try:
        items += from_extras()
    except Exception as ex:
        errors.append(f"extras.json: {ex}")
    # 결과 발표가 두 달 넘게 지난 회차는 뺌
    cutoff = (date.today() - timedelta(days=60)).isoformat()
    keep = {}
    for e in items:
        last = e.get("notification") or (e.get("rebuttal_end") or e.get("deadline")
                                         or (e.get("event") or [""])[-1])[:10]
        if last >= cutoff:
            keep[e["name"]] = e
    items = sorted(keep.values(), key=lambda e: e.get("deadline", ""))
    json.dump({"tz": "Asia/Seoul",
               "cycles": items}, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(items)}개 회차 저장", *errors, sep="\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
