"""IACR 학회 공식 일정(json/metadata.json)을 받아 iacr.json으로 저장합니다.

IACR 사이트는 브라우저에서 바로 읽을 수 없어서(CORS 헤더 없음) GitHub Actions가
하루 한 번 이 스크립트를 돌려 같은 저장소에 사본을 둡니다. 위젯은 이 사본을 읽습니다.

학회마다 필드 이름이 다르고(EUROCRYPT는 earlyRejb/rebEnd, CRYPTO·ASIACRYPT는
firstRound/rebuttalDue), 아직 공지 전인 회차에는 템플릿 날짜가 남아 있어서
연도가 맞지 않는 값은 버립니다.
"""
import json
import re
import sys
import urllib.request
from datetime import date, datetime

CONFS = ["crypto", "eurocrypt", "asiacrypt"]
FIELDS = {
    "deadline": ["submitdate"],
    "rebuttal_start": ["earlyRejb", "firstRound"],
    "rebuttal_end": ["rebEnd", "rebuttalDue"],
    "notification": ["notificationdate", "finalNotif"],
    "camera_ready": ["cameraReady", "finalVers"],
    "start": ["startdate"],
    "end": ["enddate"],
}
FORMATS = ["%Y-%m-%d", "%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%d %B %Y", "%b. %d, %Y"]


def parse_date(text):
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if not text or re.search(r"TBD|TBA", text, re.I):
        return None
    for f in FORMATS:
        try:
            return datetime.strptime(text, f).date()
        except ValueError:
            pass
    return None


def fetch(conf, year):
    url = f"https://{conf}.iacr.org/{year}/json/metadata.json"
    req = urllib.request.Request(url, headers={"User-Agent": "pacl-conference-schedule"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def normalize(conf, year, meta):
    # 템플릿을 그대로 복사해 둔 회차(id 1234, 장소 TBD)는 날짜를 믿을 수 없음
    if meta.get("id") == 1234 or str(meta.get("location", "")).strip().upper() == "TBD":
        return None
    out = {
        "conf": conf.upper(),
        "year": year,
        "link": f"https://{conf}.iacr.org/{year}/",
        "place": meta.get("location") or "",
    }
    for key, names in FIELDS.items():
        for n in names:
            d = parse_date(meta.get(n))
            # 회차 연도 ±1년을 벗어나면 템플릿 값으로 보고 버림
            if d and year - 1 <= d.year <= year + 1:
                out[key] = d.isoformat()
                break
    if "rebuttal_start" in out and "rebuttal_end" in out and out["rebuttal_start"] > out["rebuttal_end"]:
        del out["rebuttal_start"]
    return out if len(out) > 4 else None


def main(path="iacr.json"):
    this = date.today().year
    items, errors = [], []
    for conf in CONFS:
        for year in (this - 1, this, this + 1, this + 2):
            try:
                n = normalize(conf, year, fetch(conf, year))
                if n:
                    items.append(n)
            except Exception as e:  # 404: 아직 사이트가 없는 회차
                errors.append(f"{conf} {year}: {e}")
    if not items:
        print("IACR에서 아무것도 받지 못했습니다. 기존 파일을 유지합니다.", file=sys.stderr)
        print("\n".join(errors), file=sys.stderr)
        return 1
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"source": "IACR json/metadata.json", "conferences": items}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"{len(items)}개 회차 저장")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
