"""
아이폰 / 모바일용 52주 신저가 반등 후보 스크리너 (Streamlit Cloud 배포용 · 비밀번호 잠금 포함)

Streamlit Cloud 배포 시:
  - GitHub 저장소에 app.py, requirements.txt 두 파일만 올리면 됩니다.
  - Streamlit Cloud -> App Settings -> Secrets 에 아래 한 줄을 넣으면 비밀번호가 적용됩니다:
        APP_PASSWORD = "원하는비밀번호"
"""

from __future__ import annotations

import csv
import hmac
import html
import http.cookiejar
import io
import json
import random
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

KR_SKIP_PREFIXES = (
    "KODEX", "TIGER", "KBSTAR", "RISE", "ACE", "SOL", "HANARO", "ARIRANG",
    "KOSEF", "PLUS", "TIMEFOLIO", "WOORI", "KIWOOM", "1Q", "TREX", "SMART",
    "FOCUS", "HK ", "BNK ", "VITA", "KoAct", "UNICORN",
)

KR_FALLBACK: List[Tuple[str, str, str]] = [
    # KOSPI 반도체 / IT / 전기전자 / 전력기기
    ("005930.KS", "삼성전자", "KOSPI"), ("000660.KS", "SK하이닉스", "KOSPI"),
    ("373220.KS", "LG에너지솔루션", "KOSPI"), ("006400.KS", "삼성SDI", "KOSPI"),
    ("066570.KS", "LG전자", "KOSPI"), ("009150.KS", "삼성전기", "KOSPI"),
    ("018260.KS", "삼성에스디에스", "KOSPI"), ("011070.KS", "LG이노텍", "KOSPI"),
    ("034220.KS", "LG디스플레이", "KOSPI"), ("042700.KS", "한미반도체", "KOSPI"),
    ("000990.KS", "DB하이텍", "KOSPI"), ("267260.KS", "HD현대일렉트릭", "KOSPI"),
    ("298040.KS", "효성중공업", "KOSPI"), ("010120.KS", "LS ELECTRIC", "KOSPI"),
    # KOSPI 자동차 / 부품
    ("005380.KS", "현대차", "KOSPI"), ("000270.KS", "기아", "KOSPI"),
    ("012330.KS", "현대모비스", "KOSPI"), ("086280.KS", "현대글로비스", "KOSPI"),
    ("011210.KS", "현대위아", "KOSPI"), ("161390.KS", "한국타이어앤테크놀로지", "KOSPI"),
    ("204320.KS", "HL만도", "KOSPI"), ("018880.KS", "한온시스템", "KOSPI"),
    # KOSPI 바이오 / 헬스케어
    ("207940.KS", "삼성바이오로직스", "KOSPI"), ("068270.KS", "셀트리온", "KOSPI"),
    ("000100.KS", "유한양행", "KOSPI"), ("128940.KS", "한미약품", "KOSPI"),
    ("326030.KS", "SK바이오팜", "KOSPI"), ("302440.KS", "SK바이오사이언스", "KOSPI"),
    ("006280.KS", "녹십자", "KOSPI"), ("069620.KS", "대웅제약", "KOSPI"),
    # KOSPI 금융 / 보험 / 증권 / 지주
    ("105560.KS", "KB금융", "KOSPI"), ("055550.KS", "신한지주", "KOSPI"),
    ("086790.KS", "하나금융지주", "KOSPI"), ("316140.KS", "우리금융지주", "KOSPI"),
    ("138040.KS", "메리츠금융지주", "KOSPI"), ("024110.KS", "기업은행", "KOSPI"),
    ("032830.KS", "삼성생명", "KOSPI"), ("000810.KS", "삼성화재", "KOSPI"),
    ("005830.KS", "DB손해보험", "KOSPI"), ("001450.KS", "현대해상", "KOSPI"),
    ("006800.KS", "미래에셋증권", "KOSPI"), ("071050.KS", "한국금융지주", "KOSPI"),
    ("016360.KS", "삼성증권", "KOSPI"), ("005940.KS", "NH투자증권", "KOSPI"),
    ("323410.KS", "카카오뱅크", "KOSPI"), ("377300.KS", "카카오페이", "KOSPI"),
    ("028260.KS", "삼성물산", "KOSPI"), ("003550.KS", "LG", "KOSPI"),
    ("034730.KS", "SK", "KOSPI"), ("078930.KS", "GS", "KOSPI"),
    ("001040.KS", "CJ", "KOSPI"), ("000880.KS", "한화", "KOSPI"),
    # KOSPI 인터넷 / 게임 / 엔터 / 통신
    ("035420.KS", "NAVER", "KOSPI"), ("035720.KS", "카카오", "KOSPI"),
    ("259960.KS", "크래프톤", "KOSPI"), ("036570.KS", "엔씨소프트", "KOSPI"),
    ("251270.KS", "넷마블", "KOSPI"), ("352820.KS", "하이브", "KOSPI"),
    ("017670.KS", "SK텔레콤", "KOSPI"), ("030200.KS", "KT", "KOSPI"),
    ("032640.KS", "LG유플러스", "KOSPI"),
    # KOSPI 조선 / 방산 / 중공업 / 건설 / 운송
    ("329180.KS", "HD현대중공업", "KOSPI"), ("009540.KS", "HD한국조선해양", "KOSPI"),
    ("042660.KS", "한화오션", "KOSPI"), ("010140.KS", "삼성중공업", "KOSPI"),
    ("012450.KS", "한화에어로스페이스", "KOSPI"), ("064350.KS", "현대로템", "KOSPI"),
    ("079550.KS", "LIG넥스원", "KOSPI"), ("047810.KS", "한국항공우주", "KOSPI"),
    ("034020.KS", "두산에너빌리티", "KOSPI"), ("241560.KS", "두산밥캣", "KOSPI"),
    ("000720.KS", "현대건설", "KOSPI"), ("028050.KS", "삼성E&A", "KOSPI"),
    ("006360.KS", "GS건설", "KOSPI"), ("047040.KS", "대우건설", "KOSPI"),
    ("011200.KS", "HMM", "KOSPI"), ("003490.KS", "대한항공", "KOSPI"),
    ("028670.KS", "팬오션", "KOSPI"),
    # KOSPI 철강 / 화학 / 에너지 / 소재
    ("005490.KS", "POSCO홀딩스", "KOSPI"), ("003670.KS", "포스코퓨처엠", "KOSPI"),
    ("010130.KS", "고려아연", "KOSPI"), ("004020.KS", "현대제철", "KOSPI"),
    ("051910.KS", "LG화학", "KOSPI"), ("096770.KS", "SK이노베이션", "KOSPI"),
    ("010950.KS", "S-Oil", "KOSPI"), ("011170.KS", "롯데케미칼", "KOSPI"),
    ("011780.KS", "금호석유", "KOSPI"), ("015760.KS", "한국전력", "KOSPI"),
    ("036460.KS", "한국가스공사", "KOSPI"), ("009830.KS", "한화솔루션", "KOSPI"),
    # KOSPI 소비재 / 유통 / 식품 / 화장품
    ("033780.KS", "KT&G", "KOSPI"), ("090430.KS", "아모레퍼시픽", "KOSPI"),
    ("051900.KS", "LG생활건강", "KOSPI"), ("097950.KS", "CJ제일제당", "KOSPI"),
    ("271560.KS", "오리온", "KOSPI"), ("004370.KS", "농심", "KOSPI"),
    ("003230.KS", "삼양식품", "KOSPI"), ("000080.KS", "하이트진로", "KOSPI"),
    ("139480.KS", "이마트", "KOSPI"), ("004170.KS", "신세계", "KOSPI"),
    ("023530.KS", "롯데쇼핑", "KOSPI"), ("008770.KS", "호텔신라", "KOSPI"),
    ("282330.KS", "BGF리테일", "KOSPI"), ("021240.KS", "코웨이", "KOSPI"),
    # KOSDAQ 핵심 우량주 30개
    ("247540.KQ", "에코프로비엠", "KOSDAQ"), ("086520.KQ", "에코프로", "KOSDAQ"),
    ("196170.KQ", "알테오젠", "KOSDAQ"), ("028300.KQ", "HLB", "KOSDAQ"),
    ("141080.KQ", "리가켐바이오", "KOSDAQ"), ("000250.KQ", "삼천당제약", "KOSDAQ"),
    ("145020.KQ", "휴젤", "KOSDAQ"), ("214150.KQ", "클래시스", "KOSDAQ"),
    ("058470.KQ", "리노공업", "KOSDAQ"), ("403870.KQ", "HPSP", "KOSDAQ"),
    ("263750.KQ", "펄어비스", "KOSDAQ"), ("293490.KQ", "카카오게임즈", "KOSDAQ"),
    ("035900.KQ", "JYP Ent.", "KOSDAQ"), ("041510.KQ", "에스엠", "KOSDAQ"),
    ("122870.KQ", "와이지엔터테인먼트", "KOSDAQ"), ("253450.KQ", "스튜디오드래곤", "KOSDAQ"),
    ("066970.KQ", "엘앤에프", "KOSDAQ"), ("278280.KQ", "천보", "KOSDAQ"),
    ("039030.KQ", "이오테크닉스", "KOSDAQ"), ("240810.KQ", "원익IPS", "KOSDAQ"),
    ("036930.KQ", "주성엔지니어링", "KOSDAQ"), ("084370.KQ", "유진테크", "KOSDAQ"),
    ("095340.KQ", "ISC", "KOSDAQ"), ("067310.KQ", "하나마이크론", "KOSDAQ"),
    ("214450.KQ", "파마리서치", "KOSDAQ"), ("086900.KQ", "메디톡스", "KOSDAQ"),
    ("237690.KQ", "에스티팜", "KOSDAQ"), ("298380.KQ", "에이비엘바이오", "KOSDAQ"),
    ("277810.KQ", "레인보우로보틱스", "KOSDAQ"), ("064760.KQ", "티씨케이", "KOSDAQ"),
]

US_FALLBACK: List[Tuple[str, str, str]] = [
    ("AAPL", "Apple", "US"), ("MSFT", "Microsoft", "US"), ("NVDA", "NVIDIA", "US"),
    ("AMZN", "Amazon", "US"), ("GOOGL", "Alphabet", "US"), ("META", "Meta Platforms", "US"),
    ("TSLA", "Tesla", "US"), ("AVGO", "Broadcom", "US"), ("AMD", "AMD", "US"),
    ("INTC", "Intel", "US"), ("QCOM", "Qualcomm", "US"), ("ADBE", "Adobe", "US"),
    ("CRM", "Salesforce", "US"), ("PYPL", "PayPal", "US"), ("DIS", "Walt Disney", "US"),
    ("NKE", "Nike", "US"), ("SBUX", "Starbucks", "US"), ("JNJ", "Johnson & Johnson", "US"),
    ("PFE", "Pfizer", "US"), ("UNH", "UnitedHealth", "US"),
]


@dataclass
class FilterConfig:
    max_above_low_pct: float = 15.0
    min_drop_high_pct: float = 20.0
    min_rev_growth_pct: float = 0.0
    min_op_margin_pct: float = 0.0
    max_per: float = 30.0
    max_debt_to_equity: float = 200.0
    strict_fundamentals: bool = True


def is_kr_common_stock(name: str) -> bool:
    clean = name.strip()
    if not clean:
        return False
    upper = clean.upper()
    for pfx in KR_SKIP_PREFIXES:
        if upper.startswith(pfx.upper()):
            return False
    if "스팩" in clean or "ETN" in upper or "ETF" in upper or "리츠" in clean:
        return False
    if clean.endswith(("우", "우B", "우C", "우(전환)")):
        return False
    return True


def parse_naver_market_sum_html(page_html: str, market: str) -> List[Tuple[str, str, str]]:
    suffix = ".KS" if market == "KOSPI" else ".KQ"
    pattern = re.compile(r'href="/item/main\.naver\?code=(\d{6})"[^>]*class="tltle"[^>]*>([^<]+)</a>')
    items: List[Tuple[str, str, str]] = []
    seen = set()
    for code, raw_name in pattern.findall(page_html):
        name = html.unescape(raw_name).strip()
        if not is_kr_common_stock(name):
            continue
        ticker = f"{code}{suffix}"
        if ticker not in seen:
            seen.add(ticker)
            items.append((ticker, name, market))
    return items


def parse_sp500_csv(csv_text: str) -> List[Tuple[str, str, str]]:
    items: List[Tuple[str, str, str]] = []
    seen = set()
    for row in csv.DictReader(io.StringIO(csv_text)):
        sym = (row.get("Symbol") or "").strip().replace(".", "-")
        name = (row.get("Security") or row.get("Name") or sym).strip()
        if sym and sym not in seen:
            seen.add(sym)
            items.append((sym, name, "US"))
    return items


class YahooClient:
    def __init__(self, timeout: int = 10, delay_sec: float = 0.05) -> None:
        self.timeout = timeout
        self.delay_sec = delay_sec
        self.cookie_jar = http.cookiejar.CookieJar()
        ctx = ssl._create_unverified_context()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookie_jar),
            urllib.request.HTTPSHandler(context=ctx),
        )
        self.crumb: Optional[str] = None

    def _get_text(self, url: str, encoding: str = "utf-8", retries: int = 2) -> str:
        for attempt in range(retries + 1):
            if self.delay_sec > 0:
                time.sleep(self.delay_sec * (0.7 + random.random() * 0.6))
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "text/html,application/json,text/plain,*/*",
                },
            )
            try:
                with self.opener.open(req, timeout=self.timeout) as resp:
                    return resp.read().decode(encoding, errors="replace")
            except urllib.error.HTTPError as err:
                if err.code == 429 and attempt < retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise
            except Exception:
                if attempt < retries:
                    time.sleep(0.4 * (attempt + 1))
                    continue
                raise
        return ""

    def init_crumb(self) -> bool:
        try:
            try:
                self._get_text("https://fc.yahoo.com", retries=0)
            except urllib.error.HTTPError:
                pass
            crumb = self._get_text("https://query1.finance.yahoo.com/v1/test/getcrumb", retries=1).strip()
            if crumb and "<" not in crumb:
                self.crumb = crumb
                return True
        except Exception:
            pass
        return False

    def fetch_kr_universe(self, kospi_limit: int = 200, kosdaq_limit: int = 100) -> List[Tuple[str, str, str]]:
        collected: List[Tuple[str, str, str]] = []
        seen = set()
        for market, sosok, target in (("KOSPI", 0, kospi_limit), ("KOSDAQ", 1, kosdaq_limit)):
            count = 0
            max_pages = max(2, (target // 35) + 3)
            for page in range(1, max_pages + 1):
                if count >= target:
                    break
                url = f"https://finance.naver.com/sise/sise_market_sum.naver?sosok={sosok}&page={page}"
                try:
                    raw_html = self._get_text(url, encoding="cp949", retries=1)
                    page_items = parse_naver_market_sum_html(raw_html, market)
                    if not page_items:
                        break
                    for item in page_items:
                        if item[0] not in seen:
                            seen.add(item[0])
                            collected.append(item)
                            count += 1
                            if count >= target:
                                break
                except Exception:
                    break
        return collected if len(collected) >= 30 else list(KR_FALLBACK)

    def fetch_us_universe(self) -> List[Tuple[str, str, str]]:
        csv_url = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"
        try:
            items = parse_sp500_csv(self._get_text(csv_url, retries=1))
            if len(items) >= 400:
                return items
        except Exception:
            pass
        return list(US_FALLBACK)

    def fetch_chart_meta(self, ticker: str) -> Optional[dict]:
        encoded = urllib.parse.quote(ticker, safe="")
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?range=1y&interval=1d"
        try:
            data = json.loads(self._get_text(url, retries=2))
            res_list = data.get("chart", {}).get("result") or []
            if not res_list:
                return None
            result = res_list[0]
            meta = result.get("meta") or {}
            quote = (result.get("indicators", {}).get("quote") or [{}])[0]
            closes = [c for c in (quote.get("close") or []) if c is not None and c > 0]
            lows = [v for v in (quote.get("low") or []) if v is not None and v > 0]
            highs = [v for v in (quote.get("high") or []) if v is not None and v > 0]
            price = meta.get("regularMarketPrice") or (closes[-1] if closes else None)
            low_52w = meta.get("fiftyTwoWeekLow") or (min(lows) if lows else (min(closes) if closes else None))
            high_52w = meta.get("fiftyTwoWeekHigh") or (max(highs) if highs else (max(closes) if closes else None))
            return {"price": price, "low_52w": low_52w, "high_52w": high_52w, "currency": meta.get("currency")}
        except Exception:
            return None

    def fetch_fundamentals(self, ticker: str) -> Dict[str, Optional[float]]:
        if not self.crumb:
            return {}
        encoded = urllib.parse.quote(ticker, safe="")
        crumb_q = urllib.parse.quote(self.crumb, safe="")
        url = (
            f"https://query1.finance.yahoo.com/v10/finance/quoteSummary/{encoded}"
            f"?modules=financialData,defaultKeyStatistics,summaryDetail&crumb={crumb_q}"
        )
        try:
            data = json.loads(self._get_text(url, retries=2))
            res_list = data.get("quoteSummary", {}).get("result") or []
            if not res_list:
                return {}
            block = res_list[0]
            fin = block.get("financialData") or {}
            stats = block.get("defaultKeyStatistics") or {}
            summary = block.get("summaryDetail") or {}

            def raw(obj: dict, key: str) -> Optional[float]:
                val = obj.get(key)
                if isinstance(val, dict):
                    v = val.get("raw")
                    return float(v) if isinstance(v, (int, float)) else None
                return float(val) if isinstance(val, (int, float)) else None

            return {
                "per": raw(summary, "trailingPE") or raw(stats, "forwardPE"),
                "pbr": raw(stats, "priceToBook"),
                "rev_growth": raw(fin, "revenueGrowth"),
                "op_margin": raw(fin, "operatingMargins"),
                "roe": raw(fin, "returnOnEquity"),
                "debt_to_equity": raw(fin, "debtToEquity"),
                "target_price": raw(fin, "targetMeanPrice"),
            }
        except Exception:
            return {}


def evaluate_row(
    ticker: str,
    name: str,
    market: str,
    chart_meta: dict,
    fin: Dict[str, Optional[float]],
    cfg: FilterConfig,
) -> Optional[dict]:
    price = chart_meta.get("price")
    low_52w = chart_meta.get("low_52w")
    high_52w = chart_meta.get("high_52w")
    if not price or not low_52w or not high_52w or low_52w <= 0 or high_52w <= 0:
        return None

    above_low = ((price - low_52w) / low_52w) * 100.0
    drop_high = ((high_52w - price) / high_52w) * 100.0
    rec_up = ((high_52w - price) / price) * 100.0

    if above_low > cfg.max_above_low_pct or drop_high < cfg.min_drop_high_pct:
        return None

    per = fin.get("per")
    rev_pct = fin["rev_growth"] * 100.0 if fin.get("rev_growth") is not None else None
    op_pct = fin["op_margin"] * 100.0 if fin.get("op_margin") is not None else None
    roe_pct = fin["roe"] * 100.0 if fin.get("roe") is not None else None
    debt_eq = fin.get("debt_to_equity")
    target_price = fin.get("target_price")
    tgt_up = ((target_price - price) / price) * 100.0 if target_price and target_price > 0 else None

    has_fin = per is not None and rev_pct is not None and op_pct is not None
    if has_fin:
        if op_pct <= cfg.min_op_margin_pct or rev_pct < cfg.min_rev_growth_pct:
            return None
        if per <= 0 or per > cfg.max_per:
            return None
        if debt_eq is not None and debt_eq > cfg.max_debt_to_equity:
            return None
    elif cfg.strict_fundamentals:
        return None

    c_low = above_low <= 10.0
    c_drop = drop_high >= 25.0
    c_per = per is not None and (5.0 <= per <= 20.0)
    c_rev = rev_pct is not None and (rev_pct >= 5.0)
    c_op = op_pct is not None and (op_pct >= 10.0)
    c_roe = roe_pct is not None and (roe_pct >= 10.0)
    c_debt = debt_eq is not None and (debt_eq <= 150.0)
    passed = int(c_low) + int(c_drop) + int(c_per) + int(c_rev) + int(c_op) + int(c_roe) + int(c_debt)

    roe_ok = c_roe if roe_pct is not None else True
    debt_ok = c_debt if debt_eq is not None else True
    verdict = "유력 후보" if (c_low and c_drop and c_per and c_rev and c_op and roe_ok and debt_ok) else "제외"

    low_score = max(0.0, 30.0 * (1.0 - above_low / 20.0))
    drop_score = min(20.0, max(0.0, (drop_high / 60.0) * 20.0))
    if has_fin:
        score = round(
            low_score + drop_score
            + min(20.0, max(0.0, (rev_pct / 30.0) * 20.0))
            + min(15.0, max(0.0, (op_pct / 25.0) * 15.0))
            + min(15.0, max(0.0, ((30.0 - per) / 25.0) * 15.0)),
            1,
        )
    else:
        score = round((low_score + drop_score) * 2.0, 1)

    if ticker.endswith((".KS", ".KQ")):
        link = f"https://finance.naver.com/item/main.naver?code={ticker.split('.')[0]}"
    else:
        link = f"https://finance.yahoo.com/quote/{urllib.parse.quote(ticker, safe='')}"

    return {
        "시장": market,
        "종목명": name,
        "티커": ticker,
        "현재가": round(float(price), 2),
        "저점대비(%)": round(above_low, 1),
        "고점하락(%)": round(-drop_high, 1),
        "전고점회복여력(%)": round(rec_up, 1),
        "평균목표주가": round(float(target_price), 2) if target_price else None,
        "목표가대비여력(%)": round(tgt_up, 1) if tgt_up is not None else None,
        "PER": round(per, 1) if per is not None else None,
        "매출성장(%)": round(rev_pct, 1) if rev_pct is not None else None,
        "영업이익률(%)": round(op_pct, 1) if op_pct is not None else None,
        "ROE(%)": round(roe_pct, 1) if roe_pct is not None else None,
        "부채비율(%)": round(debt_eq, 0) if debt_eq is not None else None,
        "충족개수": passed,
        "반등점수": score,
        "판정": verdict,
        "상세링크": link,
    }


def check_password() -> bool:
    """Streamlit Secrets(APP_PASSWORD) 기반 개인 비밀번호 잠금 화면."""
    try:
        expected_pw = str(st.secrets.get("APP_PASSWORD", "1234"))
    except Exception:
        expected_pw = "1234"

    if st.session_state.get("authed"):
        return True

    st.markdown("### 나만의 52주 신저가 반등 스크리너")
    st.caption("개인 전용 앱입니다. 설정한 비밀번호를 입력해 주세요.")
    with st.form("login_form"):
        pw = st.text_input("비밀번호", type="password", placeholder="비밀번호 입력")
        submitted = st.form_submit_button("잠금 해제", use_container_width=True, type="primary")
        if submitted:
            if hmac.compare_digest(pw.encode("utf-8"), expected_pw.encode("utf-8")):
                st.session_state["authed"] = True
                st.rerun()
            else:
                st.error("비밀번호가 올바르지 않습니다.")
    return False


def main() -> None:
    st.set_page_config(
        page_title="52주 신저가 반등 스크리너",
        page_icon="📈",
        layout="wide",
    )

    if not check_password():
        return

    # Sidebar Controls
    with st.sidebar:
        st.header("스캔 조건 설정")
        market_choice = st.radio(
            "조회 시장",
            ["한국 균형형 (최대 300개)", "미국 S&P 500 (약 500개)", "한국 + 미국 전체 (최대 800개)"],
            index=0,
        )
        max_above_low = st.slider("52주 최저가 대비 허용 상승폭 (%)", 5, 30, 15)
        min_drop_high = st.slider("52주 최고가 대비 최소 하락폭 (%)", 10, 60, 20)
        min_rev_growth = st.slider("최소 매출 성장률 (%)", -10, 30, 0)
        max_per = st.slider("최대 PER (배)", 5, 50, 30)

        st.divider()
        if st.button("앱 잠그기 (로그아웃)", use_container_width=True):
            st.session_state["authed"] = False
            st.rerun()

    st.title("52주 신저가 흑자·성장 반등 스크리너")
    st.caption("아이폰 모바일 최적화 · 공개 시세·재무·증권사 목표주가 기반 1차 정량 필터")

    run_clicked = st.button("지금 스캔 시작", type="primary", use_container_width=True)

    if run_clicked:
        client = YahooClient()
        has_crumb = client.init_crumb()
        universe: List[Tuple[str, str, str]] = []

        with st.status("최신 종목 목록을 불러오는 중...", expanded=False) as status:
            kr_cnt, us_cnt = 0, 0
            if "한국" in market_choice:
                kr_list = client.fetch_kr_universe(200, 100)
                kr_cnt = len(kr_list)
                universe.extend(kr_list)
            if "미국" in market_choice:
                us_list = client.fetch_us_universe()
                us_cnt = len(us_list)
                universe.extend(us_list)
            status.update(label=f"총 {len(universe)}개 종목 확보 완료 (한국 {kr_cnt}개 · 미국 {us_cnt}개)", state="complete")

        cfg = FilterConfig(
            max_above_low_pct=float(max_above_low),
            min_drop_high_pct=float(min_drop_high),
            min_rev_growth_pct=float(min_rev_growth),
            max_per=float(max_per),
            strict_fundamentals=has_crumb,
        )

        prog = st.progress(0, text=f"0 / {len(universe)} 종목 스캔 중...")
        matched: List[dict] = []
        done = 0

        def task(item: Tuple[str, str, str]) -> Optional[dict]:
            ticker, name, mkt = item
            meta = client.fetch_chart_meta(ticker)
            if not meta or not meta.get("price") or not meta.get("low_52w") or not meta.get("high_52w"):
                return None
            p, lo, hi = meta["price"], meta["low_52w"], meta["high_52w"]
            if lo <= 0 or hi <= 0:
                return None
            if ((p - lo) / lo) * 100.0 > cfg.max_above_low_pct:
                return None
            if ((hi - p) / hi) * 100.0 < cfg.min_drop_high_pct:
                return None
            fin = client.fetch_fundamentals(ticker) if has_crumb else {}
            return evaluate_row(ticker, name, mkt, meta, fin, cfg)

        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = [pool.submit(task, it) for it in universe]
            for fut in as_completed(futures):
                done += 1
                res = fut.result()
                if res is not None:
                    matched.append(res)
                if done % 10 == 0 or done == len(universe):
                    prog.progress(done / len(universe), text=f"{done} / {len(universe)} 스캔 완료 (후보 {len(matched)}개)")

        prog.empty()
        matched.sort(key=lambda r: (r["충족개수"], r["반등점수"]), reverse=True)
        st.session_state["results_df"] = pd.DataFrame(matched)
        st.session_state["last_scan_time"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        st.session_state["total_scanned"] = len(universe)

    df: Optional[pd.DataFrame] = st.session_state.get("results_df")
    if df is None:
        st.info("위 **'지금 스캔 시작'** 버튼을 누르면 실시간 52주 저점 반등 후보를 조회합니다. 조건은 왼쪽 상단 메뉴(>)에서 조절할 수 있습니다.")
        return

    if df.empty:
        st.warning("현재 조건을 만족하는 종목이 없습니다. 왼쪽 메뉴에서 허용 상승폭이나 PER 조건을 조금 완화해 보세요.")
        return

    # KPI Summary
    top_cnt = int((df["판정"] == "유력 후보").sum())
    avg_rec = float(df["전고점회복여력(%)"].mean())
    tgt_valid = df["목표가대비여력(%)"].dropna()
    avg_tgt = f"{tgt_valid.mean():+.1f}%" if not tgt_valid.empty else "-"

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("1차 통과 종목", f"{len(df)}개", f"총 {st.session_state.get('total_scanned', 0)}개 중")
    c2.metric("유력 후보 (7대 기준)", f"{top_cnt}개")
    c3.metric("평균 전고점 여력", f"+{avg_rec:.1f}%")
    c4.metric("평균 목표가 여력", avg_tgt)

    # Chart (Top 12)
    st.subheader("상위 후보 예상 상승 여력 (%)")
    chart_df = df.head(12).set_index("종목명")[["전고점회복여력(%)", "목표가대비여력(%)"]].fillna(0)
    st.bar_chart(chart_df)

    # Filter & Search
    col_f1, col_f2 = st.columns([1, 2])
    only_pass = col_f1.checkbox("유력 후보만 보기", value=False)
    query = col_f2.text_input("종목명/티커 검색", placeholder="예: 삼성전자, NVDA")

    view_df = df.copy()
    if only_pass:
        view_df = view_df[view_df["판정"] == "유력 후보"]
    if query.strip():
        q = query.strip().lower()
        view_df = view_df[
            view_df["종목명"].str.lower().str.contains(q, na=False)
            | view_df["티커"].str.lower().str.contains(q, na=False)
        ]

    st.dataframe(
        view_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "상세링크": st.column_config.LinkColumn("상세", display_text="바로가기"),
            "충족개수": st.column_config.NumberColumn("충족(7점)", format="%d / 7"),
        },
    )

    csv_bytes = view_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="결과 CSV 다운로드",
        data=csv_bytes,
        file_name=f"rebound_candidates_{datetime.now().strftime('%Y%m%d')}.csv",
        mime="text/csv",
        use_container_width=True,
    )
    st.caption(f"마지막 스캔: {st.session_state.get('last_scan_time', '-')} · 본 결과는 1차 정량 참고용이며 투자 권유가 아닙니다.")


if __name__ == "__main__":
    main()