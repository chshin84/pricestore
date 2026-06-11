# 트랙 A — 가격 데이터: 제공자 + DB + 라이브러리 모듈 조사 결과

> 조사일: 2026-06-11. 대응 브리프: `daytrade_assist/docs/research/price-data-research.md`. 설계 맥락: `daytrade_assist/docs/brainstorming-notes.md`.
> 방법: deep-research 하니스(6각도 병렬 웹검색 → 17소스 페칭 → 72클레임 추출). **⚠️ 적대적 검증 단계가 세션 한도(레이트리밋)로 미실행** → 아래 사실은 **"출처 있음 / 적대적 미검증"**. 1차 출처(제공자 공식 docs·GitHub) 기반이라 신뢰도는 높으나, 가격·티어는 커밋 전 공식 페이지 재확인 권장.
> **이 findings는 pricestore repo 안에 저장**(`docs/findings.md`). 코드도 이 repo에 있음.

---

## 0. 핵심 결론 (TL;DR)

1. **US Tier A 첫 빌드 = Alpaca Market Data.** 무료 티어가 실시간 IEX + 깊은 1분봉 히스토리(RVOL substrate) + 공식 Python SDK + 전(全)거래소 상장 = 소형주 커버. 시간당 스캔 cadence엔 차고 넘침.
2. **가설 확정 — KR은 별도 어댑터 필요.** Polygon·Alpaca·Databento는 **US-only**. Twelve Data·EODHD는 KOSPI/KOSDAQ를 명목 지원하나 **한국은 EOD-only → intraday 포커스 점수화에 부적합**. → KR은 **KIS(한국투자증권) Open API** 어댑터로(공식 Python REST/WS, 무료, 000660 지원).
3. **DB = DuckDB(+Parquet 콜드 아카이브).** 임베디드·단일파일·OLAP(분봉 집계/RVOL 윈도우 쿼리에서 SQLite 압도)·앱과 파일 계약으로 공유 깔끔. TimescaleDB는 서버 프로세스라 단일사용자 로컬엔 과함.
4. **공유 DB 계약 = `D:\projects\_data\prices.duckdb`**, 앱의 유일한 v1 의존 = `recent_prices(tickers)`(읽기전용).
5. ⚠️ **RVOL 주의**: Alpaca 무료는 **IEX-only(전체 거래량의 ~2–5%)** → 절대 거래량 비대표. RVOL(=오늘 vs 전일 동시간, 둘 다 IEX)은 *자기일관*이라 방향성은 쓸 만하나, 절대량 신뢰 전엔 SIP(유료) 업그레이드 필요. 어댑터에 `feed` 스위치로 노출.

---

## 1. 제공자 비교표

브리프 7개 컬럼: ①해상도/실시간·지연 ②과거 intraday 깊이(RVOL용) ③US 소형주 ④**KR(000660)** ⑤레이트리밋 ⑥월 비용 ⑦API 품질.

| 제공자 | ① 해상도/지연 | ② 과거 intraday 깊이 | ③ US 소형주 | ④ **KR** | ⑤ 레이트리밋 | ⑥ 월 비용(2026) | ⑦ API 품질 |
|---|---|---|---|---|---|---|---|
| **Alpaca Market Data** ★추천 | 1m/5m/1d. 무료=**실시간 IEX** WS; 무료 SIP 히스토리는 end가 **15분 지연** 필요 | **무료로 깊은 1분봉**(수년치). RVOL 충분 | **YES**(전거래소 상장) | **NO**(US/OTC만) | 플랜별(무료 넉넉) | **무료**(IEX). Algo Trader Plus **$99**=풀 SIP 실시간 | REST+**WebSocket**, **공식 Python SDK(alpaca-py)** |
| **Polygon.io / Massive** | 틱~1d. 무료=지연/EOD. 실시간 SIP=Advanced | Developer+ 수년 히스토리 | **YES**(전거래소) | **NO** | 티어별 | Basic 무료, **Developer $79**(딥히스토리), **Advanced ~$199**(실시간 SIP) | REST+WS, 공식 Python client |
| **Databento** | 분/틱, OHLCV 스키마. 실시간+히스토리 | 전(全)히스토리(usage 기반) | **YES**(15개 US 거래소 컨솔리데이티드) | **NO**(US/글로벌, 한국주식 미광고) | usage 기반 | **사용량 과금**(전문가급, 가변) | REST/라이브, 공식 Python SDK |
| **Tiingo** | 일봉 + **분봉**. **실시간 아님** | 분봉 제공 | 추정 YES(US+중국) | **NO** | 티어별 | **Starter $10**, **Power $50** | REST, Python(커뮤니티) |
| **Twelve Data** | 분봉(US 실시간). **한국=EOD only** | US 분봉 | YES | △ **명목(XKRX/XKOS)이나 EOD-only → intraday 불가** | 무료 8req/min·800/day | 무료/유료 티어 | REST+WS, 공식 Python SDK |
| **EODHD** | 분봉(US 중심). 한국 intraday 제한적 | US 분봉 | YES | △ KO/XKRX·KQ/XKOS 상장하나 intraday는 사실상 US 위주 | 티어별 | 저가($19.99~$79.99) | REST, Python |
| **Finnhub** | 분봉(stock/candle). US 실시간 쿼트 | 분봉(무료 제한 변동) | YES(유동종목) | △ 유료 Premium만 | **무료 60/min** | 무료~Premium $99 | REST+WS, Python |
| **Alpha Vantage** | TIME_SERIES_INTRADAY 1/5/15/30/60m | 분봉 히스토리 | YES | △ 일부 글로벌, 보장X | **무료 25/day(인트라데이 불가)** | Premium **$49.99~$249.99** | REST, Python(커뮤니티) |
| **IBKR(브로커)** | 실시간(거래소 데이터 구독별). 글로벌(한국 포함 가능) | 가능하나 제한·복잡 | YES | △ 가능(데이터 구독+계좌) | 페이싱 제한 엄격 | 데이터 구독료 별도 | TWS/Gateway 상시구동, ib_insync. **무거움** |
| **KIS(한국투자증권)** ★KR | 국내주식 시세 분봉, 근실시간 | 국내 분봉 | — | **YES**(KOSPI/KOSDAQ, 000660·005930) | 토큰/페이싱 제한 | **무료**(계좌 필요) | REST+**WebSocket**, **공식 Python 샘플** |
| 키움 OpenAPI+ | 분봉(국내) | 국내 | — | **YES** | — | 무료(계좌) | **레거시 OCX/COM 32bit(무거움)**, 신규 REST 등장 중 |
| LS증권(이베스트) | 분봉(국내) | 국내 | — | **YES** | — | 무료(계좌) | REST/xing API |

출처: Alpaca docs(market-data-faq), Polygon/Alpaca 비교, Twelve Data exchanges/xkrx, KIS open-trading-api(GitHub), Databento/stocks, aifinhub 2026 비교, crackingmarkets, EODHD 2026 스코어카드. (전부 **적대적 미검증** — §0 경고 참조.)

---

## 2. US Tier A 추천 (1~2곳) + 근거

### ★ 1순위: **Alpaca Market Data** (무료로 시작)
- **커버리지**: 전거래소 상장 → ASTS·RKLB·IONQ·OKLO·RGTI 등 소형 모멘텀주 모두 포함(컨솔리데이티드 리스트, 큐레이션 아님).
- **RVOL용 과거 깊이**: 무료로 수년치 1분봉 → "전일 동시간대 거래강도" 계산 충분.
- **비용/지연**: 무료 IEX 실시간 + (히스토리 15분 지연). **시간당 1회 스캔엔 15분 지연도 비치명적**(브리프 cadence 완화 포인트와 정합).
- **API**: 공식 `alpaca-py` SDK, REST 스냅샷 + WS. → `src/pricestore/providers/alpaca_provider.py`로 구현 완료.
- **⚠️ 한계**: IEX-only 거래량(~2–5%). RVOL은 자기일관이라 PoC엔 OK, 절대량 신뢰 전 SIP 업그레이드.

### 2순위/대안: **Polygon.io(Massive)**
- Developer **$79/mo**로 딥 히스토리, Advanced **~$199/mo**로 풀 SIP 실시간. Alpaca IEX 커버리지가 얇다고 판명되면 승격 후보.

### 업그레이드 경로
무료 Alpaca IEX(PoC·루프 가치 증명) → **Alpaca Algo Trader Plus $99**(풀 SIP 실시간·정확 거래량) → 더 정밀/저지연 필요시 **Polygon Advanced** 또는 **Databento**(usage 기반 전문가급). Tier 전략(brainstorming-notes)과 정합: 무료로 증명 후 피처 레이어 업그레이드, provider는 주입형이라 슬롯인.

---

## 3. KR 경로 추천

**핵심 가설 확정**: US intraday 제공자(Polygon/Alpaca/Databento)는 US-only. Twelve Data·EODHD는 한국을 **명목 상장하나 EOD-only** → 분봉 RVOL/포커스 점수화 **불가**. → **KR은 반드시 별도 어댑터.**

| 옵션 | 적합성 | 비고 |
|---|---|---|
| **★ KIS(한국투자증권) Open API** | **추천** | 공식 KOSPI/KOSDAQ(000660 등), 공식 Python REST/WS 샘플, 무료(계좌). 국내주식 시세 분봉 근실시간. → `kis_provider.py` 설계 스텁 배치 |
| 키움 OpenAPI+ | 차선 | 레거시 OCX/COM 32bit 무거움(신규 REST 등장 중). KIS 우선 |
| LS증권(이베스트) | 차선 | REST/xing |
| Twelve Data/EODHD | ✗(intraday) | 한국 EOD-only. 일봉 보조엔 가능 |
| IBKR | △ | 글로벌 단일창구 가능하나 TWS 상시구동+데이터구독+페이싱으로 무거움 |

→ **권장**: 첫 빌드는 **US(Alpaca)만**. KR은 `KISProvider` 어댑터로 *나중* 추가(YAGNI). 티커 접미사(`000660.KS`)로 스토어는 provider-무관 유지. PyKis(비공식 래퍼)도 참고 가능.

---

## 4. DB 추천 — **DuckDB (+ Parquet 콜드 아카이브)**

| 후보 | intraday 시계열 적합 | 설치난이도 | 용량 | 질의속도 | 판정 |
|---|---|---|---|---|---|
| **★ DuckDB/Parquet** | OLAP 컬럼스토어, 분봉 집계/윈도우(RVOL·VWAP)에 최적. Parquet 네이티브 읽기 | **`pip install duckdb`, 서버 무**(임베디드 단일파일) | 압축 컬럼스토어 효율 | 분석쿼리 **SQLite 압도** | **채택** |
| SQLite | 행 스토어 OLTP, 단순하나 집계 느림 | 매우 쉬움(임베디드) | 보통 | 분석 집계 느림 | 보조/거부 |
| TimescaleDB(Postgres) | 시계열 전용(하이퍼테이블·연속집계)로 강력 | **서버 프로세스 필요**(무거움) | 큼(스케일) | 빠름(대규모) | 단일사용자 로컬엔 과함 |

근거: DuckDB는 임베디드 in-process OLAP — 분봉 시계열의 RVOL/VWAP/레인지확장 같은 **집계·윈도우 워크로드에서 SQLite 대비 큰 우위**(MotherDuck/influxdata 비교). 단일 파일이라 **앱과 "파일 = 계약"** 으로 공유가 깔끔(앱은 read-only로 open). 역사 누적 substrate + 나중 Parquet 파티셔닝으로 콜드 데이터 분리 가능. TimescaleDB의 멀티노드·하이퍼테이블 이점은 단일사용자 로컬 시간당 스캔엔 불필요한 운영부담.

**결정 반영**: 공유 경로 `D:\projects\_data\prices.duckdb`(`PRICESTORE_DB` env로 override). 스키마는 §5.

---

## 5. 라이브러리 API 설계 (함수 시그니처 + 벡터-레디 스키마)

브리프 스케치(`ingest`/`bars`/`rvol`/`vwap`/`state_snapshot`)를 구체화. **앱은 provider 직접 호출 안 함 — DB에서 `recent_prices`만 읽음**(invest_note2 주입 패턴). 코드는 이 repo에 구현/설계됨.

### 지금 구현 (priority 1)
```python
# pricestore/store.py — DB 계약
class PriceStore:
    def ingest(self, provider, tickers, interval="5m", lookback="1d") -> int: ...  # 쓰기(수집모듈)
    def recent_prices(self, tickers, interval="5m") -> list[RecentPrice]: ...       # 읽기(앱 v1 유일 의존)

# pricestore/providers/base.py — 주입 경계
class PriceProvider(Protocol):
    name: str
    def recent_bars(self, tickers, interval="5m", lookback="1d") -> list[Bar]: ...
# 구현체: FakeProvider(테스트) · AlpacaProvider(US Tier A) · KISProvider(KR 스텁)
```

### 나중 확장 (설계만 — `schema.py`에 DDL 보관, 미생성)
```python
def bars(self, ticker, interval, window) -> list[Bar]: ...      # 윈도우 봉 조회
def rvol(self, ticker, t) -> float: ...                          # 전일 동시간 대비 거래강도
def vwap(self, ticker, t) -> float: ...                          # 거래량가중평균가
def state_snapshot(self, ticker, t) -> StateSnapshot: ...        # ★ 벡터화 대상 순간 상태
```

### 벡터-레디 스키마 (지금: 누적만 / 나중: 임베딩 슬롯인)
```sql
-- 지금 생성 (priority 1)
CREATE TABLE bars (
    ticker VARCHAR, ts TIMESTAMPTZ, interval VARCHAR,   -- ts=봉 시작, UTC 정규화
    open DOUBLE, high DOUBLE, low DOUBLE, close DOUBLE, volume BIGINT,
    provider VARCHAR, ingested_at TIMESTAMPTZ,
    PRIMARY KEY (ticker, ts, interval)                  -- upsert 키(재수집 시 덮어쓰기)
);

-- 나중 생성 (state_snapshot — 벡터-레디. schema.py STATE_SNAPSHOT_DDL_FUTURE)
CREATE TABLE state_snapshot (
    ticker VARCHAR, t TIMESTAMPTZ,        -- 스냅샷 시점(스캔 cadence 정렬)
    last DOUBLE, prev_close DOUBLE, change_pct DOUBLE,
    vwap DOUBLE, rvol DOUBLE, range_hi DOUBLE, range_lo DOUBLE, rel_strength DOUBLE,
    features JSON,                         -- 개방형 추가 피처
    -- embedding vector(N)  ← 나중 ALTER ADD COLUMN. 지금은 미생성.
    PRIMARY KEY (ticker, t)
);
```
핵심: `state_snapshot`을 **시점+종목+결정론 피처**로 지금부터 누적(역사 안 버림) → 나중 임베딩 컬럼만 얹으면 설계의 RETRIEVE_ANALOGUES("지금과 비슷한 과거 셋업") 검색이 슬롯인. 재설계 없음.

---

## 6. 무료/최소비용으로 *지금 당장* 프로토타입 가능한 조합

**가능. 0원으로 됨.**
- **Alpaca 무료 키**(IEX 실시간 + 깊은 1분봉 히스토리) + **DuckDB**(`pip install duckdb`, 무료) + 이 repo 코드.
- 시간당 스냅샷 → `store.ingest(AlpacaProvider(), universe, "5m")` 호출, 앱은 `recent_prices` 읽기.
- 비용 발생 지점: 정확한 절대 거래량(SIP) 또는 KR 커버리지 필요할 때만.
- **로컬 파이썬 깨짐** → 검증/실행은 **Docker**로(invest_note2 패턴). `pip install -e .[alpaca,dev] && pytest`.

---

## 7. (선택) 최소 fetch 검증

로컬 파이썬 깨짐으로 미실행. Docker/curl 권장 다음 단계:
- Alpaca: `GET https://data.alpaca.markets/v2/stocks/bars?symbols=ASTS,RKLB&timeframe=5Min&feed=iex&start=...&end=...` (APCA 헤더). → `store.ingest` 경로 실측.
- KIS: 토큰 발급 후 국내주식 분봉 시세 핑(`000660`).
- DB: `duckdb` CLI로 `prices.duckdb` 열어 `SELECT * FROM bars LIMIT 5` 확인.
- 현재 repo 테스트는 **FakeProvider로 네트워크 없이** ingest→recent_prices 왕복 검증(`tests/test_store.py`).

---

## 부록 — 신뢰도 & 재검증 항목
- ⚠️ **모든 사실 적대적 미검증**(세션 한도로 verify 단계 미실행). 1차 출처 기반이나 가격·티어·레이트리밋은 **2026-06 기준, 변동 잦음** → 커밋 전 공식 페이지 재확인.
- 실측 권장: ① Alpaca IEX 소형주(ASTS 등) 실제 분봉 반환 ② IEX 거래량으로 RVOL 방향성 유효성 ③ KIS 분봉 근실시간 지연 ④ Polygon Developer/Advanced 정확 가격.
- 핵심 출처: docs.alpaca.markets/us/docs/market-data-faq · polygon.io/pricing · twelvedata.com/exchanges/xkrx · github.com/koreainvestment/open-trading-api · databento.com/stocks · motherduck.com/learn/duckdb-vs-sqlite-databases · influxdata.com/comparison/duckdb-vs-timescaledb
