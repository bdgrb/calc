"""매일 일별 가격을 받아 <종목>.json 으로 저장한다.
미국 종목은 Tiingo(환경변수 TIINGO_KEY), 한국 종목은 Yahoo Finance(yfinance)에서 받는다.
한 종목이 실패해도 나머지는 계속 진행하고, 실패한 종목은 기존 파일을 그대로 둔다."""
import os, json, datetime as dt, urllib.request

OUT = os.path.dirname(os.path.abspath(__file__))
US = {k: k for k in ["TECL", "TQQQ", "NAIL", "SOXL", "TNA", "FAS", "TMF", "CURE", "LABU", "UPRO"]}                      # 파일명 -> Tiingo 티커
KR = {"KOSDAQ150L": ("233740.KS", "KODEX 코스닥150레버리지"),
      "KODEX200L": ("122630.KS", "KODEX 레버리지")}                # 파일명 -> (Yahoo 티커, 이름)

def tiingo(sym):
    url = f"https://api.tiingo.com/tiingo/daily/{sym}/prices?startDate=1990-01-01&format=json&token={os.environ['TIINGO_KEY']}"
    rows = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Content-Type": "application/json"}), timeout=60))
    rows = [r for r in rows if min(r["open"], r["high"], r["low"], r["close"]) > 0]
    div, out = 1.0, []                     # 분할 보정: 그날 이후에 생긴 분할 비율을 누적해 나눔
    for r in reversed(rows):
        out.append((r["date"][:10], *(r[k] / div for k in ("open", "high", "low", "close"))))
        div *= r.get("splitFactor") or 1.0
    return out[::-1]

def yahoo(sym):
    import yfinance as yf
    df = yf.Ticker(sym).history(period="max", auto_adjust=False)
    df = df.dropna(subset=["Open", "High", "Low", "Close"])
    df = df[(df[["Open", "High", "Low", "Close"]] > 0).all(axis=1) & (df["Volume"] > 0)]
    return [(i.strftime("%Y-%m-%d"), r.Open, r.High, r.Low, r.Close) for i, r in df.iterrows()]

def save(name, label, ccy, src, rows):
    path = os.path.join(OUT, name + ".json")
    if os.path.exists(path):
        old = len(json.load(open(path, encoding="utf-8"))["dates"])
        if len(rows) < old * 0.95:
            raise RuntimeError(f"행 수가 갑자기 줄었음({old}->{len(rows)}), 기존 파일 유지")
    if len(rows) < 100:
        raise RuntimeError("데이터가 너무 적음")
    r4 = lambda i: [round(x[i], 4 if ccy == "$" else 0) for x in rows]
    json.dump({"ticker": name, "name": label, "ccy": ccy, "src": src,
               "updated": dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
               "dates": [x[0] for x in rows], "o": r4(1), "h": r4(2), "l": r4(3), "c": r4(4)},
              open(path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
    print(f"OK {name}: {len(rows)}행, {rows[0][0]} ~ {rows[-1][0]}")

os.makedirs(OUT, exist_ok=True)
for name, sym in US.items():
    try: save(name, name, "$", "Tiingo", tiingo(sym))
    except Exception as e: print(f"::warning::{name} 갱신 실패: {e}")
for name, (sym, label) in KR.items():
    try: save(name, label, "₩", "Yahoo Finance", yahoo(sym))
    except Exception as e: print(f"::warning::{name} 갱신 실패: {e}")
