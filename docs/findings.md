# 트랙 A — 가격 데이터 모듈 조사 결과 (findings)

> 이 문서는 **pricestore repo의 자체 산출물**. 참고(reference) 브리프·설계 맥락은 daytrade_assist에 있음:
> `D:\projects\daytrade_assist\docs\research\price-data-research.md` · `D:\projects\daytrade_assist\docs\brainstorming-notes.md`.
> 조사일: 2026-06-11 · 방법: 다중소스 웹조사 + 3표 적대적 검증(deep-research 하니스).
> **검증 등급**: ✅ 웹 교차검증(공식문서 다수) / ⚠ 일반지식 기반·이번 라운드 미검증(후속 확인 필요).
> **이 repo 코드와의 매핑은 §10 참조.**

---

## 0. TL;DR (1순위 산출물 = "최소 recent-price → DB")

**지금 당장 굴릴 수 있는 최소 경로:**

```
Alpaca Market Data (free, SIP 15분지연 과거봉)  →  ingest()  →  DuckDB(.duckdb 파일)  →  recent_prices(tickers)
```

- **US 제공자 1순위 = Alpaca.** free 티어 **200 req/분**(Polygon free 5 req/분의 40배) → 시간당 멀티심볼 스캔에 결정적. ✅
- **DB 1순위 = DuckDB.** 임베디드 in-process 컬럼형, 외부 서버 0, RVOL/VWAP 집계가 SQLite 대비 10~100배. 자기완결 모듈에 정확히 부합. ✅
- **KR 경로 = KIS(한국투자증권) Open API 별도 어댑터.** US intraday 제공자는 전부 KOSPI/KOSDAQ 미지원 → **"US Tier A 먼저 + KR 어댑터 나중" 가설 확정.** ✅
- **cadence 완화의 실효**: 시간당 1회 스캔이므로 Alpaca free의 **SIP 15분 지연 과거봉**이면 충분. 오히려 free 실시간(IEX, 전체 거래량 ~2.5%)보다 **지연 SIP가 소형주(ASTS·RKLB·IONQ·OKLO) 커버리지에서 우월**. → **첫 빌드 $0 가능.**

---

## 1. 제공자 비교표

| 제공자 | (1) 해상도·실시간/지연 | (2) 과거 intraday 깊이(RVOL용) | (3) US 소형주 커버 | (4) KR(000660.KS) | (5) 레이트리밋 | (6) 월 비용 | (7) API 품질 |
|---|---|---|---|---|---|---|---|
| **Alpaca** ✅ | 1m/5m 봉. free=IEX 실시간(~2.5% 볼륨) **또는** SIP 과거 **15분 지연**. 유료=SIP 실시간 | SIP 분봉 다년치(2016~). RVOL용 전일 동시간 충분 | △ IEX는 빈약 / **SIP(지연)는 양호** | ❌ US stocks/ETF/options/crypto only | **free 200/분** | **$0** / Algo Trader Plus ~**$99**(full SIP) | REST+WebSocket, 공식 Python SDK(alpaca-py), 양호 |
| **Polygon.io** ✅(부분) | 1m/5m 봉. free 실시간 없음(EOD/지연), 유료 실시간 | 분봉 다년치(유료) | ○(유료) | ❌ US only | **free 5/분** | 무료 티어 존재 / 유료 티어별(★정확액 **미확정** — 일부 출처 반증됨) | REST+WebSocket, 공식 Python SDK |
| **Alpha Vantage** ✅ | 1/5/15/30/60m 봉. 실시간성 약 | TIME_SERIES_INTRADAY(월 슬라이스, ~2년) | ○ | ⚠ KOSPI 지원 불명확(사실상 약함) | **free 25 req/일** → 멀티심볼 시간당 스캔 부적합 | $0(25/일) / **$49.99**~ | REST(JSON/CSV), 비공식 SDK |
| **Finnhub** ⚠ | 분봉 제공(유료에서 강) | 유료 깊이 | ○ | ⚠ 일부 글로벌(검증 안 됨) | 티어별 | 무료/유료(미검증) | REST+WebSocket, 공식 Python SDK |
| **Tiingo** ⚠ | IEX 기반 분단위 | 제한적 | △ | ❌(추정) | 티어별 | 저가 유료(미검증) | REST, 공식 Python SDK |
| **Twelve Data** ⚠ | 1/5m 봉, 글로벌 거래소 다수 | 유료 깊이 | ○ | ⚠ KRX 일부 가능성(미검증) | free 8/분·800/일(추정) | 무료/유료(미검증) | REST+WebSocket, 공식 Python SDK |
| **EODHD** ⚠ | intraday(1m~) + EOD 강점 | intraday 제한(최근 N개월) | ○ | ⚠ KRX(.KO/.KQ) 지원 가능성(미검증) | 티어별 | 저가 유료(미검증) | REST, 공식 Python SDK |
| **Databento** ⚠ | 틱~분봉, **고품질·고깊이** | 매우 깊음(과거 완전) | ○ | ❌ 주로 US/글로벌 선물·주식(KR 주식 불명) | 사용량 과금 | 종량제(틱은 고가) | REST+raw, 공식 Python SDK. Tier B(틱/호가) 후보 |
| **IBKR(브로커)** ⚠ | 분봉 + 틱(TWS/Web API) | 계좌·구독 의존 | ○ | △ KR은 별도 시장데이터 구독 | 페이싱 제한 | 데이터 구독료 별도 | TWS API/ib_insync, 복잡·설치난이도↑ |
| **KIS Open API** ✅ | REST 시세 + WebSocket 호가. 분봉(5분 등) | 분봉 차트 조회 가능 | — | ✅ **KOSPI/KOSDAQ 네이티브** | 계좌·앱키 기반 | **무료**(증권계좌) | REST+WebSocket, 공식 repo(Python 90%), PyKis 래퍼 |
| 키움 REST ⚠ | ka10080 주식분봉차트 | 분봉 | — | ✅ KR | 계좌 기반 | 무료 | 비공식 래퍼(younghwan91) → 나중 |
| LS(이베스트) ⚠ | 미검증 | 미검증 | — | ✅ KR(추정) | — | 무료(추정) | 미검증 |

> ⚠ 행은 이번 라운드에서 **웹 교차검증을 완료하지 못함**(예산상 8개 클레임 드롭). 채택 전 공식 문서 1차 확인 필요.

---

## 2. US Tier A 추천 — **Alpaca** (1순위), Polygon(2순위) ✅

**근거:**
1. **레이트리밋이 유스케이스를 좌우.** 유니버스(반도체·우주·데이터센터·전력망·네오클라우드) = 수십~수백 심볼을 **시간당 1회** 스캔. Alpaca free **200 req/분** vs Polygon free **5 req/분** → Alpaca가 압도적으로 적합. ✅
2. **cadence 완화가 비용을 0으로.** 시간당 스캔에선 **SIP 15분 지연 과거봉**이면 충분. free 실시간(IEX)은 전체 거래량의 ~2.5%만 봐서 **소형주에서 봉이 비거나 왜곡** → 역설적으로 **무료 SIP(지연)가 소형주에 더 정확**. ASTS·RKLB·IONQ·OKLO 모두 US 상장이라 Alpaca 유니버스에 포함.
3. **과거 intraday 깊이 = RVOL 충족.** SIP 분봉 다년치 → "전일(들) 동시간 거래량"(RVOL-TOD) 계산 가능. (핵심 체크포인트 통과.)
4. **업그레이드 경로 명확.** Tier A 입증 후 → Algo Trader Plus(~$99/mo)로 **full SIP 실시간** 승격, 코드는 동일(같은 SDK·엔드포인트). Tier B(틱+호가, Lee-Ready signed flow)는 **Databento**가 별도 후보.

**Polygon 2순위 이유:** 데이터 품질·커버리지 우수하나 **free 5 req/분**이 시간당 멀티심볼 스캔에 마찰. 정확한 유료 가격은 이번 조사에서 **반증된 출처가 있어 미확정** → 채택 시 `polygon.io/pricing` 직접 확인 필요.

**Alpha Vantage 탈락:** 분봉 해상도는 충족하나 **free 25 req/일**로 멀티심볼 스캔 불가, 유료도 $49.99~로 Alpaca free 대비 이점 없음.

---

## 3. KR 경로 추천 — **KIS(한국투자증권) Open API 별도 어댑터** ✅

**가설 확정:** Alpaca·Polygon·Databento 등 US intraday 제공자는 **KOSPI/KOSDAQ 미지원.** → 한국장(000660.KS 등)은 **별도 어댑터**로 분리. 추천 우선순위:

1. **KIS Open API (1순위, 공식).** REST 시세 + WebSocket 호가, 공식 repo `koreainvestment/open-trading-api`(Python 90%). 증권계좌+앱키로 **무료**. 국내주식 분봉 조회 지원.
2. **PyKis (Soju06/python-kis) 래퍼.** KIS를 파이써닉하게: `chart(period=5)` → 5분봉 `.df()`. 어댑터 구현 가속.
3. **키움 REST(ka10080), LS증권** — 비공식/미검증 → **나중**.

**설계 함의:** 가격 스토어 라이브러리는 **provider 주입형**(invest_note2 패턴). `UsAlpacaProvider`·`KrKisProvider`를 같은 `ingest()` 인터페이스 뒤에 두고, DB 스키마는 `market`(us/kr) 컬럼으로 통합. 앱은 여전히 `recent_prices(tickers)` 하나만 본다.

---

## 4. DB 추천 — **DuckDB** ✅

| 후보 | 적합성 | 판정 |
|---|---|---|
| **DuckDB / Parquet** | 임베디드 in-process, 컬럼형+벡터화 OLAP. RVOL/VWAP 집계 SQLite 대비 **10~100배**. `read_parquet`로 Parquet 직접 쿼리. 외부 서버 0. | ✅ **채택** |
| SQLite | 임베디드지만 row-store(OLTP). 시계열 집계·윈도우 쿼리에서 느림. | 보류 |
| TimescaleDB | 시계열 강력하나 **Postgres 서버 필요**(임베디드 없음) → 자기완결 모듈/설치난이도와 충돌. | 탈락(나중 스케일 시 재고) |

**근거:** "자기완결 모듈 + 역사 누적 + RVOL/VWAP 집계"라는 요구에 **임베디드 컬럼형 OLAP**가 정확히 맞물림. `.duckdb` 단일 파일 = 계약(DB)로서 백업·이동 간단. 대용량 시 Parquet 파티셔닝(종목/날짜)로 확장, 동일 코드로 `read_parquet`.

**주의(검증된 caveat):** VWAP/RVOL은 **세션 경계 리셋** 필요 — `groupby(거래일)`로 누적 리셋(전일 값 누수 방지).

---

## 5. 라이브러리 API 설계 (함수 시그니처 + 벡터-레디 스키마)

### 5.1 공개 함수 (모듈이 노출)

```python
# 수집 (provider → DB). provider 주입형(us/kr 어댑터 공통 인터페이스).
def ingest(provider: PriceProvider, tickers: list[str], t: datetime) -> int: ...
    # t 시점 기준 최근 봉 스냅샷을 DB에 upsert. 반환=적재된 봉 수.

# === 첫 빌드 슬라이스: 앱이 의존하는 단 하나의 읽기 API ===
def recent_prices(tickers: list[str], t: datetime | None = None) -> list[RecentPrice]: ...
    # 현재가·전일종가·전일대비% (앱 v1 데이터 의존 = 이것 하나)

# === 같은 모듈의 나중 확장 (설계만, 지금 구현 X) ===
def bars(ticker: str, interval: str, window: int, t: datetime) -> pd.DataFrame: ...   # OHLCV
def vwap(ticker: str, t: datetime) -> float: ...      # cumsum(close*vol)/cumsum(vol), 세션 리셋
def rvol(ticker: str, t: datetime, lookback_days: int = 5) -> float: ...  # 오늘 봉 vs 과거 동시간 평균(RVOL-TOD)
def state_snapshot(ticker: str, t: datetime) -> StateSnapshot: ...        # 벡터화 대상 순간상태
```

**지표 계산(검증된 공식):**
- `vwap` = `(close*volume).cumsum() / volume.cumsum()`, **`groupby(거래일)`로 세션별 리셋.** (Databento 레퍼런스)
- `rvol` = 현재 봉 거래량 / 룩백 평균. **RVOL-TOD** = 오늘 09:30봉 vs 과거 N일 09:30봉 평균 → 브리프의 "전일 동시간 N일치" 요건 충족.

### 5.2 DB 스키마 (DuckDB)

```sql
-- 원자 봉 (역사 누적, 절대 버리지 않음)
CREATE TABLE bars (
  market      VARCHAR,        -- 'us' | 'kr'  (provider 통합 축)
  ticker      VARCHAR,
  ts          TIMESTAMPTZ,    -- 봉 시작 시각(UTC 저장, 세션은 파생)
  interval    VARCHAR,        -- '1m' | '5m'
  open DOUBLE, high DOUBLE, low DOUBLE, close DOUBLE, volume BIGINT,
  source      VARCHAR,        -- 'alpaca_sip' | 'kis' ...
  ingested_at TIMESTAMPTZ,
  PRIMARY KEY (market, ticker, ts, interval)
);
CREATE INDEX idx_bars_ticker_ts ON bars(ticker, ts);
```

### 5.3 `state_snapshot` 벡터-레디 스키마 초안 (핵심)

> 지금 임베딩 X. 단 **타임스탬프+종목+상태**로 저장해 나중 임베딩만 얹으면 "유사 과거" 검색되게.

```sql
CREATE TABLE state_snapshot (
  snapshot_id   VARCHAR,        -- f"{market}:{ticker}:{ts_iso}"
  market        VARCHAR,
  ticker        VARCHAR,
  ts            TIMESTAMPTZ,    -- 이 순간상태의 시점 (벡터 검색 키)
  session       VARCHAR,        -- 'us'|'kr' (세션 정규화)
  -- --- 결정론적 피처 (사실 풀의 가격측. 한 번 계산해 저장) ---
  last          DOUBLE,         -- 현재가
  prev_close    DOUBLE,
  change_pct    DOUBLE,
  vwap          DOUBLE,
  vwap_dev_pct  DOUBLE,         -- VWAP 이탈%
  range_hi      DOUBLE,
  range_lo      DOUBLE,
  range_expansion DOUBLE,       -- 레인지 확장
  rvol_tod      DOUBLE,         -- 동시간대 RVOL
  rel_strength  DOUBLE,         -- 섹터/지수 대비 (나중)
  -- --- 벡터-레디 슬롯 (나중 임베딩만 얹음) ---
  feature_json  JSON,           -- 위 피처 + 추가 신호의 정규화 dict (임베딩 입력)
  embedding     DOUBLE[],       -- NULL로 시작 → 나중 채움 (DuckDB 배열/ VSS 확장)
  PRIMARY KEY (snapshot_id)
);
```

→ 첫 빌드는 `feature_json`까지만 채우고 `embedding`은 NULL. 나중 벡터층(Chroma/LanceDB/DuckDB-VSS)이 `feature_json`을 임베딩해 `embedding` 채우면 **재설계 없이 슬롯인.**

---

## 6. 무료/최소비용 *지금 당장* 프로토타입 조합

| 구성 | 선택 | 비용 |
|---|---|---|
| US 제공자 | **Alpaca free** (SIP 15분 지연 과거봉, 200 req/분) | **$0** |
| DB | **DuckDB** (`pip install duckdb`, 파일 1개) | **$0** |
| 라이브러리 | `ingest()` + `recent_prices()` 최소 2함수 | — |
| KR(선택) | KIS Open API(증권계좌 앱키) | **$0** |
| **합계** | | **$0** (시간당 스냅샷이면 저가/무료로 충분) |

→ 브리프 가설 검증: **시간당 스냅샷이면 무료 티어로 됨 = 참.** Tier A 가치 입증 후에만 Alpaca $99(full SIP 실시간) 또는 Databento(Tier B 틱/호가)로 승격.

---

## 7. 최소 fetch 검증 스니펫 (로컬 파이썬 깨짐 → curl/문서 기준)

**Alpaca 최근 분봉(REST, SIP, 15분 지연 free):**
```bash
# 키는 https://app.alpaca.markets 에서 발급 (Paper/Live 공통 Market Data)
curl -s "https://data.alpaca.markets/v2/stocks/bars?symbols=ASTS,RKLB,IONQ,OKLO&timeframe=5Min&limit=3&feed=sip" \
  -H "APCA-API-KEY-ID: $ALPACA_KEY" \
  -H "APCA-API-SECRET-KEY: $ALPACA_SECRET"
# → {"bars": {"ASTS": [{"t","o","h","l","c","v"}...]}}  (free는 가장 최근 15분 봉이 보류됨)
```

**DuckDB 적재(개념, Docker python:3.12 컨테이너에서):**
```python
import duckdb, requests, os
con = duckdb.connect("price_store.duckdb")
con.execute("""CREATE TABLE IF NOT EXISTS bars(
  market VARCHAR, ticker VARCHAR, ts TIMESTAMPTZ, interval VARCHAR,
  open DOUBLE,high DOUBLE,low DOUBLE,close DOUBLE,volume BIGINT,
  source VARCHAR, ingested_at TIMESTAMPTZ,
  PRIMARY KEY(market,ticker,ts,interval))""")
# resp = requests.get(...alpaca...) → rows → con.executemany("INSERT OR REPLACE INTO bars ...", rows)
```

**KIS(국내) 분봉:** PyKis 권장 — `kis.stock("000660").chart(period=5).df()` → DataFrame → 동일 `bars` 테이블에 `market='kr'`로 적재.

> ⚠ 로컬 파이썬 깨짐 → 실제 검증은 **Docker(invest_note2 패턴)** 또는 위 curl로. SSL/사내망은 invest_note2의 컨테이너 SSL 환경변수(ePrism 통과) 재사용.

---

## 8. 미검증 항목 & Caveats (정직성)

- **웹 검증 완료:** Alpaca, Alpha Vantage, Polygon(레이트리밋만), KIS/PyKis/키움, DuckDB vs SQLite vs Timescale, VWAP/RVOL 공식.
- **이번 라운드 미검증(⚠):** Databento·Finnhub·Tiingo·Twelve Data·EODHD·IBKR·LS증권의 가격/깊이/KR 지원 — 채택 전 공식 문서 1차 확인.
- **반증된 클레임(주의):** Polygon 유료 가격의 구체 액수, "Alpaca $99=stocks+crypto 번들" 류는 출처 간 불일치로 **미확정** → 결제 전 `polygon.io/pricing`·`alpaca.markets` 직접 확인.
- 가격·레이트리밋은 수시 변동. **Alpaca free의 IEX(실시간) vs SIP(15분 지연) 구분**이 소형주 품질의 핵심 — 반드시 `feed=sip`로.
- VWAP/RVOL **세션 리셋** 미적용 시 전일 누수로 값 왜곡.

## 9. 주요 출처
- Alpaca: docs.alpaca.markets/us/docs/about-market-data-api · alpaca.markets/support/usage-limit-api-calls · (Polygon 비교) alpaca.markets/learn/the-top-3-differences-between-polygon-and-alpaca-data-plans
- Alpha Vantage: alphavantage.co/documentation
- DuckDB: duckdb.org/why_duckdb · datacamp.com/blog/duckdb-vs-sqlite-complete-database-comparison · influxdata.com/comparison/duckdb-vs-timescaledb
- KR: github.com/koreainvestment/open-trading-api · github.com/Soju06/python-kis · github.com/younghwan91/kiwoom-rest-api
- 지표: databento.com/blog/vwap-python · chartschool.stockcharts.com (RVOL)

---

## 10. 이 repo 코드와의 매핑 (구현 현황)

findings의 설계가 pricestore 코드 어디에 반영됐는지. **v1은 priority-1(최소 recent-price→DB)만 구현**, 나머지는 설계/스텁.

| findings 항목 | pricestore 코드 | 상태 |
|---|---|---|
| DB 계약 경로 `prices.duckdb` | `src/pricestore/config.py` (`DEFAULT_DB_PATH`, `PRICESTORE_DB` override) | ✅ 구현 |
| `bars` 테이블(§5.2) | `src/pricestore/schema.py` `BARS_DDL` + `init_db` | ✅ 구현 |
| `ingest()` / `recent_prices()`(§5.1) | `src/pricestore/store.py` `PriceStore.ingest` / `.recent_prices` | ✅ 구현 |
| provider 주입형(§3 설계 함의) | `src/pricestore/providers/base.py` `PriceProvider` 프로토콜 + `Bar` | ✅ 구현 |
| US Tier A = Alpaca(§2), `feed=sip` 권장 | `src/pricestore/providers/alpaca_provider.py` (`feed` 스위치 노출) | ✅ 구현 |
| KR = KIS 별도 어댑터(§3) | `src/pricestore/providers/kis_provider.py` | ⏸ 설계 스텁(YAGNI) |
| 테스트(네트워크 없이) | `src/pricestore/providers/fake.py` + `tests/test_store.py` | ✅ 구현 |
| `state_snapshot` 벡터-레디(§5.3), RVOL/VWAP(§5.1) | `schema.py` `STATE_SNAPSHOT_DDL_FUTURE`(미생성) | ⏸ 설계만 |

**v1 코드 ↔ findings 설계 차이(의도된 단순화):**
- 코드의 `bars`는 `market`(us/kr) 컬럼이 아직 없음 — §5.2 설계의 `market` 통합 축은 **KR 어댑터 도입 시 추가**(US-only v1엔 불필요). `provider` 컬럼이 출처는 구분.
- 실행 검증은 로컬 파이썬 깨짐으로 미수행 → Docker에서 `pip install -e .[alpaca,dev] && pytest`.

---
*deep-research 하니스: 5각도·20소스 fetch·76클레임 추출·25검증·22확정·3기각. 정확 수치는 채택 시점 재확인 권장.*
