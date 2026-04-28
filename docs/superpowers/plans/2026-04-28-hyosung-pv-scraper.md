# Hyosung PV 발전 데이터 수집 시스템 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** pv.hyosung.com에서 다수 계정의 태양광 발전 데이터를 자동 수집하고 REST API로 제3자에게 제공한다.

**Architecture:** Playwright 기반 멀티 계정 스크래퍼 + Throttled Executor(동시 실행 제어) + SQLite 저장소 + FastAPI 제공 레이어. 초기 1회는 전체 이력 수집(historical), 이후 하루 5회 시간별 데이터만 수집 후 내부 집계(incremental).

**Tech Stack:** Python 3.11+, Playwright, BeautifulSoup4, APScheduler, SQLite, FastAPI, python-dotenv, PyYAML

---

## 파일 구조

```
hyosung-pv-scraper/
├── config/
│   ├── config.yaml          # 실행 모드, throttle, 스케줄 설정
│   └── accounts.yaml        # 계정 목록 (비밀번호는 .env)
├── src/
│   ├── models.py            # DataRecord 데이터클래스
│   ├── scraper/
│   │   ├── login.py         # ASP.NET 로그인 (VIEWSTATE 추출 포함)
│   │   └── collector.py     # 페이지별 HTML 수집, 세션 만료 재로그인
│   ├── pipeline/
│   │   ├── parser.py        # HTML 테이블 → raw dict 목록
│   │   ├── validator.py     # 필드 검사, completeness_score 산정
│   │   ├── normalizer.py    # 숫자 파싱, 형식 통일
│   │   └── aggregator.py    # hourly → daily/monthly/yearly 집계
│   ├── executor/
│   │   └── throttled.py     # max_concurrent, delay, jitter 워커 제어
│   ├── output/
│   │   ├── base.py          # OutputAdapter ABC
│   │   ├── sqlite.py        # SQLite 저장
│   │   └── api.py           # FastAPI 엔드포인트
│   ├── scheduler/
│   │   └── scheduler.py     # APScheduler historical/incremental 모드
│   └── logger/
│       └── logger.py        # 구조화 로깅, 성공률 집계
├── tests/
│   ├── test_login.py
│   ├── test_collector.py
│   ├── test_parser.py
│   ├── test_validator.py
│   ├── test_normalizer.py
│   ├── test_aggregator.py
│   ├── test_throttled.py
│   ├── test_sqlite.py
│   └── test_api.py
├── data/                    # SQLite DB 저장 위치
├── logs/
├── .env
├── .gitignore
├── requirements.txt
└── main.py
```

---

## Task 1: 프로젝트 초기 설정

**Files:**
- Create: `requirements.txt`
- Create: `config/config.yaml`
- Create: `config/accounts.yaml`
- Create: `.env`
- Create: `.gitignore`

- [ ] **Step 1: requirements.txt 작성**

```
playwright==1.44.0
beautifulsoup4==4.12.3
apscheduler==3.10.4
fastapi==0.111.0
uvicorn==0.30.1
python-dotenv==1.0.1
pyyaml==6.0.1
pytest==8.2.0
pytest-asyncio==0.23.7
httpx==0.27.0
```

- [ ] **Step 2: config/config.yaml 작성**

```yaml
scheduler:
  run_mode: historical          # historical | incremental
  incremental_runs_per_day: 5   # 하루 수집 횟수 (incremental 모드)

executor:
  max_concurrent: 2
  delay_between_seconds: 30
  jitter_seconds: 10

output:
  type: sqlite
  path: ./data/results.db

scraper:
  base_url: https://pv.hyosung.com
  login_url: https://pv.hyosung.com/SrMain/SM010.aspx
  data_urls:
    hourly: https://pv.hyosung.com/SrStMng/SSM010.aspx
    daily: https://pv.hyosung.com/SrStMng/SSM030.aspx
    monthly: https://pv.hyosung.com/SrStMng/SSM050.aspx
    yearly: https://pv.hyosung.com/SrStMng/SSM055.aspx
  retry_max: 3
  retry_backoff_seconds: [1, 2, 4]
  headless: true
```

- [ ] **Step 3: config/accounts.yaml 작성**

```yaml
accounts:
  - id: acc1
    username: user001
  - id: acc2
    username: user002
```

- [ ] **Step 4: .env 작성**

```
ACC1_PASSWORD=your_password_here
ACC2_PASSWORD=your_password_here
```

- [ ] **Step 5: .gitignore 작성**

```
.env
accounts.yaml
data/
logs/
__pycache__/
*.pyc
.pytest_cache/
```

- [ ] **Step 6: Python 패키지 init 파일 및 conftest 생성**

```bash
# 패키지 인식을 위한 __init__.py 생성
touch src/__init__.py
touch src/scraper/__init__.py
touch src/pipeline/__init__.py
touch src/executor/__init__.py
touch src/output/__init__.py
touch src/scheduler/__init__.py
touch src/logger/__init__.py
touch tests/__init__.py
```

`conftest.py` (프로젝트 루트):
```python
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
```

`pytest.ini` (프로젝트 루트):
```ini
[pytest]
asyncio_mode = auto
```

- [ ] **Step 7: 의존성 설치 및 Playwright 브라우저 설치**

```bash
pip install -r requirements.txt
playwright install chromium
```

Expected output: `chromium` 브라우저 다운로드 완료 메시지

- [ ] **Step 8: Commit**

```bash
git add requirements.txt config/ .gitignore conftest.py pytest.ini src/ tests/
git commit -m "chore: project setup and configuration"
```

---

## Task 2: DataRecord 모델

**Files:**
- Create: `src/models.py`
- Create: `tests/test_models.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
# tests/test_models.py
from datetime import datetime
from src.models import DataRecord

def test_datarecord_defaults():
    r = DataRecord(account_id="acc1", data_type="hourly", period="2026-04-28 14:00")
    assert r.kwh is None
    assert r.generation_hours is None
    assert r.extra_fields == {}
    assert r.completeness_score == 0.0
    assert r.validation_status == "pending"
    assert r.version == 1
    assert isinstance(r.collected_at, datetime)

def test_datarecord_with_values():
    r = DataRecord(
        account_id="acc1",
        data_type="daily",
        period="2026-04-28",
        kwh=123.45,
        generation_hours=5.5,
    )
    assert r.kwh == 123.45
    assert r.generation_hours == 5.5
```

- [ ] **Step 2: 테스트 실행 — 실패 확인**

```bash
pytest tests/test_models.py -v
```

Expected: `ModuleNotFoundError: No module named 'src'`

- [ ] **Step 3: src/models.py 구현**

```python
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class DataRecord:
    account_id: str
    data_type: str          # hourly / daily / monthly / yearly
    period: str             # "2026-04-28 14:00" / "2026-04-28" / "2026-04" / "2026"
    kwh: float | None = None
    generation_hours: float | None = None
    extra_fields: dict = field(default_factory=dict)
    completeness_score: float = 0.0
    validation_status: str = "pending"  # pending / passed / partial / failed
    collected_at: datetime = field(default_factory=datetime.utcnow)
    version: int = 1
```

- [ ] **Step 4: 테스트 실행 — 통과 확인**

```bash
pytest tests/test_models.py -v
```

Expected: `2 passed`

- [ ] **Step 5: Commit**

```bash
git add src/models.py tests/test_models.py
git commit -m "feat: add DataRecord model"
```

---

## Task 3: 로그인 모듈 (ASP.NET VIEWSTATE 처리)

**Files:**
- Create: `src/scraper/login.py`
- Create: `tests/test_login.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
# tests/test_login.py
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from src.scraper.login import extract_viewstate_fields, login

def test_extract_viewstate_fields():
    html = """
    <input name="__VIEWSTATE" value="abc123" />
    <input name="__VIEWSTATEGENERATOR" value="5329A822" />
    <input name="__EVENTVALIDATION" value="xyz789" />
    """
    fields = extract_viewstate_fields(html)
    assert fields["__VIEWSTATE"] == "abc123"
    assert fields["__VIEWSTATEGENERATOR"] == "5329A822"
    assert fields["__EVENTVALIDATION"] == "xyz789"

def test_extract_viewstate_fields_missing_raises():
    html = "<html><body></body></html>"
    with pytest.raises(ValueError, match="VIEWSTATE"):
        extract_viewstate_fields(html)
```

- [ ] **Step 2: 테스트 실행 — 실패 확인**

```bash
pytest tests/test_login.py -v
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: src/scraper/login.py 구현**

```python
import asyncio
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright, BrowserContext, Page

LOGIN_URL = "https://pv.hyosung.com/SrMain/SM010.aspx"
LOGIN_SUCCESS_INDICATOR = "/SrMain/SM020.aspx"  # 로그인 후 리다이렉트 URL 패턴


def extract_viewstate_fields(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    fields = {}
    for name in ["__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION"]:
        tag = soup.find("input", {"name": name})
        if tag is None:
            raise ValueError(f"VIEWSTATE field '{name}' not found in HTML")
        fields[name] = tag.get("value", "")
    return fields


async def login(username: str, password: str, headless: bool = True) -> tuple[object, BrowserContext]:
    playwright = await async_playwright().start()
    browser = await playwright.chromium.launch(headless=headless)
    context = await browser.new_context()
    page = await context.new_page()

    await page.goto(LOGIN_URL)
    html = await page.content()
    viewstate = extract_viewstate_fields(html)

    await page.fill("#Txt_1", username)
    await page.fill("#Txt_2", password)
    await page.click("#imageField")
    await page.wait_for_load_state("networkidle")

    current_url = page.url
    if "SM010" in current_url:
        await context.close()
        await browser.close()
        await playwright.stop()
        raise RuntimeError(f"Login failed for user '{username}': still on login page")

    await page.close()
    return playwright, context


def is_session_expired(page: Page) -> bool:
    return "SM010" in page.url
```

- [ ] **Step 4: 테스트 실행 — 통과 확인**

```bash
pytest tests/test_login.py::test_extract_viewstate_fields tests/test_login.py::test_extract_viewstate_fields_missing_raises -v
```

Expected: `2 passed`

- [ ] **Step 5: Commit**

```bash
git add src/scraper/login.py tests/test_login.py
git commit -m "feat: add ASP.NET login module with VIEWSTATE extraction"
```

---

## Task 4: 데이터 수집기 (Collector)

**Files:**
- Create: `src/scraper/collector.py`
- Create: `tests/test_collector.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
# tests/test_collector.py
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from src.scraper.collector import Collector, DataType

def test_data_type_urls():
    assert DataType.HOURLY.url == "https://pv.hyosung.com/SrStMng/SSM010.aspx"
    assert DataType.DAILY.url == "https://pv.hyosung.com/SrStMng/SSM030.aspx"
    assert DataType.MONTHLY.url == "https://pv.hyosung.com/SrStMng/SSM050.aspx"
    assert DataType.YEARLY.url == "https://pv.hyosung.com/SrStMng/SSM055.aspx"

@pytest.mark.asyncio
async def test_collect_returns_html():
    mock_page = AsyncMock()
    mock_page.url = "https://pv.hyosung.com/SrStMng/SSM010.aspx"
    mock_page.content = AsyncMock(return_value="<html><table></table></html>")
    mock_context = AsyncMock()
    mock_context.new_page = AsyncMock(return_value=mock_page)

    collector = Collector(context=mock_context, account_id="acc1")
    html = await collector.collect_page(DataType.HOURLY)
    assert "<html>" in html
```

- [ ] **Step 2: 테스트 실행 — 실패 확인**

```bash
pytest tests/test_collector.py -v
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: src/scraper/collector.py 구현**

```python
import asyncio
from enum import Enum
from playwright.async_api import BrowserContext
from src.scraper.login import is_session_expired, login


class DataType(Enum):
    HOURLY = "hourly"
    DAILY = "daily"
    MONTHLY = "monthly"
    YEARLY = "yearly"

    @property
    def url(self) -> str:
        urls = {
            "hourly": "https://pv.hyosung.com/SrStMng/SSM010.aspx",
            "daily": "https://pv.hyosung.com/SrStMng/SSM030.aspx",
            "monthly": "https://pv.hyosung.com/SrStMng/SSM050.aspx",
            "yearly": "https://pv.hyosung.com/SrStMng/SSM055.aspx",
        }
        return urls[self.value]


class Collector:
    def __init__(self, context: BrowserContext, account_id: str,
                 username: str = "", password: str = "", headless: bool = True):
        self.context = context
        self.account_id = account_id
        self._username = username
        self._password = password
        self._headless = headless
        self._playwright = None

    async def collect_page(self, data_type: DataType, retry: int = 3) -> str:
        backoff = [1, 2, 4]
        for attempt in range(retry):
            try:
                page = await self.context.new_page()
                await page.goto(data_type.url)
                await page.wait_for_load_state("networkidle")

                if is_session_expired(page):
                    await page.close()
                    await self._relogin()
                    continue

                html = await page.content()
                await page.close()
                return html
            except Exception:
                await asyncio.sleep(backoff[min(attempt, len(backoff) - 1)])
                if attempt == retry - 1:
                    raise
        return ""

    async def _relogin(self):
        await self.context.close()
        self._playwright, self.context = await login(
            self._username, self._password, self._headless
        )

    async def collect_all_historical(self) -> dict[str, str]:
        results = {}
        for dt in DataType:
            results[dt.value] = await self.collect_page(dt)
        return results

    async def collect_incremental(self) -> str:
        return await self.collect_page(DataType.HOURLY)
```

- [ ] **Step 4: 테스트 실행 — 통과 확인**

```bash
pytest tests/test_collector.py -v
```

Expected: `2 passed`

- [ ] **Step 5: Commit**

```bash
git add src/scraper/collector.py tests/test_collector.py
git commit -m "feat: add data collector with session expiry recovery"
```

---

## Task 5: HTML 파서

**Files:**
- Create: `src/pipeline/parser.py`
- Create: `tests/test_parser.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
# tests/test_parser.py
import pytest
from src.pipeline.parser import parse_table

SAMPLE_HTML = """
<html><body>
<table>
  <thead>
    <tr><th>시간</th><th>발전량(kWh)</th><th>발전시간(h)</th></tr>
  </thead>
  <tbody>
    <tr><td>00:00</td><td>1,234.56</td><td>1.0</td></tr>
    <tr><td>01:00</td><td>0</td><td>0</td></tr>
  </tbody>
</table>
</body></html>
"""

EMPTY_HTML = "<html><body><p>데이터 없음</p></body></html>"

def test_parse_table_returns_rows():
    rows = parse_table(SAMPLE_HTML)
    assert len(rows) == 2
    assert rows[0]["시간"] == "00:00"
    assert rows[0]["발전량(kWh)"] == "1,234.56"
    assert rows[0]["발전시간(h)"] == "1.0"

def test_parse_table_empty_returns_empty_list():
    rows = parse_table(EMPTY_HTML)
    assert rows == []

def test_parse_table_strips_whitespace():
    html = """
    <table>
      <thead><tr><th> 시간 </th></tr></thead>
      <tbody><tr><td> 00:00 </td></tr></tbody>
    </table>
    """
    rows = parse_table(html)
    assert rows[0]["시간"] == "00:00"
```

- [ ] **Step 2: 테스트 실행 — 실패 확인**

```bash
pytest tests/test_parser.py -v
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: src/pipeline/parser.py 구현**

```python
from bs4 import BeautifulSoup


def parse_table(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if table is None:
        return []

    headers = [th.get_text(strip=True) for th in table.find_all("th")]
    if not headers:
        return []

    rows = []
    tbody = table.find("tbody") or table
    for tr in tbody.find_all("tr"):
        cells = [td.get_text(strip=True) for td in tr.find_all("td")]
        if not cells:
            continue
        # 헤더 수와 셀 수가 다를 경우 짧은 쪽에 맞춤
        row = dict(zip(headers, cells))
        rows.append(row)

    return rows
```

- [ ] **Step 4: 테스트 실행 — 통과 확인**

```bash
pytest tests/test_parser.py -v
```

Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add src/pipeline/parser.py tests/test_parser.py
git commit -m "feat: add HTML table parser"
```

---

## Task 6: 유효성 검사기 (Validator)

**Files:**
- Create: `src/pipeline/validator.py`
- Create: `tests/test_validator.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
# tests/test_validator.py
import pytest
from src.models import DataRecord
from src.pipeline.validator import validate

def _make_record(**kwargs):
    defaults = dict(account_id="acc1", data_type="hourly", period="2026-04-28 14:00")
    defaults.update(kwargs)
    return DataRecord(**defaults)

def test_passed_when_all_fields_present():
    r = _make_record(kwh=100.0, generation_hours=2.5)
    result = validate(r)
    assert result.validation_status == "passed"
    assert result.completeness_score == 100.0

def test_partial_when_kwh_missing():
    r = _make_record(kwh=None, generation_hours=2.5)
    result = validate(r)
    assert result.validation_status == "partial"
    assert result.completeness_score == 50.0

def test_failed_when_all_missing():
    r = _make_record(kwh=None, generation_hours=None)
    result = validate(r)
    assert result.validation_status == "failed"
    assert result.completeness_score == 0.0

def test_failed_when_kwh_negative():
    r = _make_record(kwh=-1.0, generation_hours=2.5)
    result = validate(r)
    assert result.validation_status == "failed"

def test_failed_when_generation_hours_exceeds_24():
    r = _make_record(kwh=100.0, generation_hours=25.0)
    result = validate(r)
    assert result.validation_status == "failed"
```

- [ ] **Step 2: 테스트 실행 — 실패 확인**

```bash
pytest tests/test_validator.py -v
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: src/pipeline/validator.py 구현**

```python
from src.models import DataRecord

REQUIRED_FIELDS = ["kwh", "generation_hours"]


def validate(record: DataRecord) -> DataRecord:
    present = 0
    total = len(REQUIRED_FIELDS)

    for field in REQUIRED_FIELDS:
        val = getattr(record, field)
        if val is not None:
            present += 1

    score = (present / total) * 100.0

    # 이상값 탐지
    if record.kwh is not None and record.kwh < 0:
        record.validation_status = "failed"
        record.completeness_score = score
        return record

    if record.generation_hours is not None and record.generation_hours > 24:
        record.validation_status = "failed"
        record.completeness_score = score
        return record

    if score == 100.0:
        record.validation_status = "passed"
    elif score > 0:
        record.validation_status = "partial"
    else:
        record.validation_status = "failed"

    record.completeness_score = score
    return record
```

- [ ] **Step 4: 테스트 실행 — 통과 확인**

```bash
pytest tests/test_validator.py -v
```

Expected: `5 passed`

- [ ] **Step 5: Commit**

```bash
git add src/pipeline/validator.py tests/test_validator.py
git commit -m "feat: add validator with completeness scoring"
```

---

## Task 7: 정규화기 (Normalizer)

**Files:**
- Create: `src/pipeline/normalizer.py`
- Create: `tests/test_normalizer.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
# tests/test_normalizer.py
import pytest
from src.models import DataRecord
from src.pipeline.normalizer import normalize, parse_raw_rows

def test_parse_number_with_comma():
    rows = [{"발전량(kWh)": "1,234.56", "발전시간(h)": "2.5", "기타": "값"}]
    record = parse_raw_rows(rows, account_id="acc1", data_type="hourly", period="2026-04-28 14:00")
    assert record.kwh == 1234.56
    assert record.generation_hours == 2.5

def test_parse_zero_kwh():
    rows = [{"발전량(kWh)": "0", "발전시간(h)": "0"}]
    record = parse_raw_rows(rows, account_id="acc1", data_type="hourly", period="2026-04-28 00:00")
    assert record.kwh == 0.0
    assert record.generation_hours == 0.0

def test_parse_empty_string_as_none():
    rows = [{"발전량(kWh)": "", "발전시간(h)": ""}]
    record = parse_raw_rows(rows, account_id="acc1", data_type="hourly", period="2026-04-28 00:00")
    assert record.kwh is None
    assert record.generation_hours is None

def test_extra_columns_stored_in_extra_fields():
    rows = [{"발전량(kWh)": "100", "발전시간(h)": "1.0", "CO2절감(kg)": "50"}]
    record = parse_raw_rows(rows, account_id="acc1", data_type="hourly", period="2026-04-28 01:00")
    assert "CO2절감(kg)" in record.extra_fields
```

- [ ] **Step 2: 테스트 실행 — 실패 확인**

```bash
pytest tests/test_normalizer.py -v
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: src/pipeline/normalizer.py 구현**

```python
from src.models import DataRecord

KWH_COLUMN_KEYWORDS = ["발전량", "kwh", "생산량"]
HOURS_COLUMN_KEYWORDS = ["발전시간", "시간"]


def _parse_float(value: str) -> float | None:
    if value is None or value.strip() == "" or value.strip() == "-":
        return None
    cleaned = value.replace(",", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def _find_column(columns: list[str], keywords: list[str]) -> str | None:
    for col in columns:
        for kw in keywords:
            if kw.lower() in col.lower():
                return col
    return None


def parse_raw_rows(rows: list[dict], account_id: str, data_type: str, period: str) -> DataRecord:
    if not rows:
        return DataRecord(account_id=account_id, data_type=data_type, period=period)

    # 여러 행이 있을 경우 합산 (시간별 페이지에서 복수 행 반환 가능)
    columns = list(rows[0].keys())
    kwh_col = _find_column(columns, KWH_COLUMN_KEYWORDS)
    hours_col = _find_column(columns, HOURS_COLUMN_KEYWORDS)

    total_kwh = None
    total_hours = None
    extra: dict = {}

    for row in rows:
        if kwh_col:
            val = _parse_float(row.get(kwh_col, ""))
            if val is not None:
                total_kwh = (total_kwh or 0.0) + val

        if hours_col:
            val = _parse_float(row.get(hours_col, ""))
            if val is not None:
                total_hours = (total_hours or 0.0) + val

        for col, cell in row.items():
            if col not in (kwh_col, hours_col):
                extra.setdefault(col, []).append(cell)

    return DataRecord(
        account_id=account_id,
        data_type=data_type,
        period=period,
        kwh=total_kwh,
        generation_hours=total_hours,
        extra_fields={k: v[0] if len(v) == 1 else v for k, v in extra.items()},
    )


def normalize(rows: list[dict], account_id: str, data_type: str, period: str) -> DataRecord:
    return parse_raw_rows(rows, account_id=account_id, data_type=data_type, period=period)
```

- [ ] **Step 4: 테스트 실행 — 통과 확인**

```bash
pytest tests/test_normalizer.py -v
```

Expected: `4 passed`

- [ ] **Step 5: Commit**

```bash
git add src/pipeline/normalizer.py tests/test_normalizer.py
git commit -m "feat: add normalizer with flexible column detection"
```

---

## Task 8: 집계기 (Aggregator) — hourly → daily/monthly/yearly

**Files:**
- Create: `src/pipeline/aggregator.py`
- Create: `tests/test_aggregator.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
# tests/test_aggregator.py
import pytest
from src.models import DataRecord
from src.pipeline.aggregator import aggregate_daily, aggregate_monthly, aggregate_yearly

def _hourly(period: str, kwh: float, hours: float) -> DataRecord:
    return DataRecord(account_id="acc1", data_type="hourly",
                      period=period, kwh=kwh, generation_hours=hours,
                      validation_status="passed", completeness_score=100.0)

def test_aggregate_daily_sums_kwh_and_hours():
    records = [
        _hourly("2026-04-28 00:00", 10.0, 1.0),
        _hourly("2026-04-28 01:00", 20.0, 1.0),
        _hourly("2026-04-28 02:00", 30.0, 1.0),
    ]
    daily = aggregate_daily(records, account_id="acc1", date="2026-04-28")
    assert daily.kwh == 60.0
    assert daily.generation_hours == 3.0
    assert daily.data_type == "daily"
    assert daily.period == "2026-04-28"

def test_aggregate_daily_excludes_failed_records():
    records = [
        _hourly("2026-04-28 00:00", 10.0, 1.0),
        DataRecord(account_id="acc1", data_type="hourly", period="2026-04-28 01:00",
                   kwh=None, generation_hours=None, validation_status="failed"),
    ]
    daily = aggregate_daily(records, account_id="acc1", date="2026-04-28")
    assert daily.kwh == 10.0

def test_aggregate_monthly_sums_daily():
    daily_records = [
        DataRecord(account_id="acc1", data_type="daily", period="2026-04-01",
                   kwh=100.0, generation_hours=5.0, validation_status="passed"),
        DataRecord(account_id="acc1", data_type="daily", period="2026-04-02",
                   kwh=200.0, generation_hours=6.0, validation_status="passed"),
    ]
    monthly = aggregate_monthly(daily_records, account_id="acc1", month="2026-04")
    assert monthly.kwh == 300.0
    assert monthly.period == "2026-04"
    assert monthly.data_type == "monthly"

def test_aggregate_yearly_sums_monthly():
    monthly_records = [
        DataRecord(account_id="acc1", data_type="monthly", period="2026-01",
                   kwh=1000.0, generation_hours=50.0, validation_status="passed"),
        DataRecord(account_id="acc1", data_type="monthly", period="2026-02",
                   kwh=2000.0, generation_hours=60.0, validation_status="passed"),
    ]
    yearly = aggregate_yearly(monthly_records, account_id="acc1", year="2026")
    assert yearly.kwh == 3000.0
    assert yearly.period == "2026"
    assert yearly.data_type == "yearly"
```

- [ ] **Step 2: 테스트 실행 — 실패 확인**

```bash
pytest tests/test_aggregator.py -v
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: src/pipeline/aggregator.py 구현**

```python
from src.models import DataRecord
from datetime import datetime


def _sum_records(records: list[DataRecord], account_id: str,
                 data_type: str, period: str) -> DataRecord:
    valid = [r for r in records if r.validation_status != "failed"]
    total_kwh = sum(r.kwh for r in valid if r.kwh is not None) or None
    total_hours = sum(r.generation_hours for r in valid if r.generation_hours is not None) or None
    score = (len(valid) / len(records) * 100.0) if records else 0.0

    return DataRecord(
        account_id=account_id,
        data_type=data_type,
        period=period,
        kwh=total_kwh,
        generation_hours=total_hours,
        completeness_score=score,
        validation_status="passed" if score == 100.0 else ("partial" if score > 0 else "failed"),
    )


def aggregate_daily(hourly_records: list[DataRecord], account_id: str, date: str) -> DataRecord:
    return _sum_records(hourly_records, account_id, "daily", date)


def aggregate_monthly(daily_records: list[DataRecord], account_id: str, month: str) -> DataRecord:
    return _sum_records(daily_records, account_id, "monthly", month)


def aggregate_yearly(monthly_records: list[DataRecord], account_id: str, year: str) -> DataRecord:
    return _sum_records(monthly_records, account_id, "yearly", year)
```

- [ ] **Step 4: 테스트 실행 — 통과 확인**

```bash
pytest tests/test_aggregator.py -v
```

Expected: `4 passed`

- [ ] **Step 5: Commit**

```bash
git add src/pipeline/aggregator.py tests/test_aggregator.py
git commit -m "feat: add aggregator for hourly->daily->monthly->yearly rollup"
```

---

## Task 9: SQLite 저장 어댑터

**Files:**
- Create: `src/output/base.py`
- Create: `src/output/sqlite.py`
- Create: `tests/test_sqlite.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
# tests/test_sqlite.py
import pytest
import tempfile
import os
from src.models import DataRecord
from src.output.sqlite import SQLiteAdapter

@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "test.db")

def test_save_and_retrieve(db_path):
    adapter = SQLiteAdapter(db_path)
    adapter.setup()
    r = DataRecord(account_id="acc1", data_type="hourly",
                   period="2026-04-28 14:00", kwh=100.0,
                   generation_hours=2.5, validation_status="passed",
                   completeness_score=100.0)
    adapter.save(r)
    results = adapter.query(account_id="acc1", data_type="hourly")
    assert len(results) == 1
    assert results[0].kwh == 100.0
    assert results[0].generation_hours == 2.5

def test_upsert_increments_version(db_path):
    adapter = SQLiteAdapter(db_path)
    adapter.setup()
    r = DataRecord(account_id="acc1", data_type="hourly",
                   period="2026-04-28 14:00", kwh=100.0,
                   generation_hours=2.5, validation_status="passed",
                   completeness_score=100.0)
    adapter.save(r)
    r2 = DataRecord(account_id="acc1", data_type="hourly",
                    period="2026-04-28 14:00", kwh=110.0,
                    generation_hours=2.5, validation_status="passed",
                    completeness_score=100.0)
    adapter.save(r2)
    results = adapter.query(account_id="acc1", data_type="hourly",
                            period="2026-04-28 14:00")
    assert len(results) == 2
    assert results[1].version == 2
```

- [ ] **Step 2: 테스트 실행 — 실패 확인**

```bash
pytest tests/test_sqlite.py -v
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: src/output/base.py 구현**

```python
from abc import ABC, abstractmethod
from src.models import DataRecord


class OutputAdapter(ABC):
    @abstractmethod
    def setup(self) -> None: ...

    @abstractmethod
    def save(self, record: DataRecord) -> None: ...

    @abstractmethod
    def query(self, account_id: str, data_type: str | None = None,
              period: str | None = None) -> list[DataRecord]: ...
```

- [ ] **Step 4: src/output/sqlite.py 구현**

```python
import sqlite3
import json
from datetime import datetime
from src.models import DataRecord
from src.output.base import OutputAdapter

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS generation_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL,
    data_type TEXT NOT NULL,
    period TEXT NOT NULL,
    kwh REAL,
    generation_hours REAL,
    extra_fields TEXT,
    completeness_score REAL,
    validation_status TEXT,
    collected_at TEXT,
    version INTEGER DEFAULT 1
)
"""


class SQLiteAdapter(OutputAdapter):
    def __init__(self, path: str):
        self.path = path

    def setup(self) -> None:
        with sqlite3.connect(self.path) as conn:
            conn.execute(CREATE_TABLE)

    def save(self, record: DataRecord) -> None:
        with sqlite3.connect(self.path) as conn:
            # 동일 account+type+period 기존 최고 version 조회
            row = conn.execute(
                "SELECT MAX(version) FROM generation_data "
                "WHERE account_id=? AND data_type=? AND period=?",
                (record.account_id, record.data_type, record.period)
            ).fetchone()
            version = (row[0] or 0) + 1

            conn.execute(
                "INSERT INTO generation_data "
                "(account_id, data_type, period, kwh, generation_hours, "
                "extra_fields, completeness_score, validation_status, collected_at, version) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    record.account_id, record.data_type, record.period,
                    record.kwh, record.generation_hours,
                    json.dumps(record.extra_fields, ensure_ascii=False),
                    record.completeness_score, record.validation_status,
                    record.collected_at.isoformat(), version,
                )
            )

    def query(self, account_id: str, data_type: str | None = None,
              period: str | None = None) -> list[DataRecord]:
        sql = "SELECT * FROM generation_data WHERE account_id=?"
        params: list = [account_id]
        if data_type:
            sql += " AND data_type=?"
            params.append(data_type)
        if period:
            sql += " AND period=?"
            params.append(period)
        sql += " ORDER BY version ASC"

        with sqlite3.connect(self.path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(sql, params).fetchall()

        return [
            DataRecord(
                account_id=r["account_id"],
                data_type=r["data_type"],
                period=r["period"],
                kwh=r["kwh"],
                generation_hours=r["generation_hours"],
                extra_fields=json.loads(r["extra_fields"] or "{}"),
                completeness_score=r["completeness_score"],
                validation_status=r["validation_status"],
                collected_at=datetime.fromisoformat(r["collected_at"]),
                version=r["version"],
            )
            for r in rows
        ]
```

- [ ] **Step 5: 테스트 실행 — 통과 확인**

```bash
pytest tests/test_sqlite.py -v
```

Expected: `2 passed`

- [ ] **Step 6: Commit**

```bash
git add src/output/base.py src/output/sqlite.py tests/test_sqlite.py
git commit -m "feat: add SQLite output adapter with version tracking"
```

---

## Task 10: Throttled Executor (멀티 계정 병렬 제어)

**Files:**
- Create: `src/executor/throttled.py`
- Create: `tests/test_throttled.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
# tests/test_throttled.py
import asyncio
import pytest
from unittest.mock import AsyncMock
from src.executor.throttled import ThrottledExecutor

@pytest.mark.asyncio
async def test_all_tasks_complete():
    results = []

    async def worker(account_id: str):
        results.append(account_id)

    executor = ThrottledExecutor(max_concurrent=2, delay_between=0, jitter=0)
    accounts = ["acc1", "acc2", "acc3"]
    await executor.run(accounts, worker)

    assert sorted(results) == ["acc1", "acc2", "acc3"]

@pytest.mark.asyncio
async def test_failed_worker_does_not_stop_others():
    results = []

    async def worker(account_id: str):
        if account_id == "acc2":
            raise RuntimeError("acc2 failed")
        results.append(account_id)

    executor = ThrottledExecutor(max_concurrent=2, delay_between=0, jitter=0)
    accounts = ["acc1", "acc2", "acc3"]
    errors = await executor.run(accounts, worker)

    assert sorted(results) == ["acc1", "acc3"]
    assert "acc2" in errors

@pytest.mark.asyncio
async def test_max_concurrent_respected():
    active = []
    peak = []

    async def worker(account_id: str):
        active.append(account_id)
        peak.append(len(active))
        await asyncio.sleep(0.05)
        active.remove(account_id)

    executor = ThrottledExecutor(max_concurrent=2, delay_between=0, jitter=0)
    await executor.run(["a", "b", "c", "d"], worker)
    assert max(peak) <= 2
```

- [ ] **Step 2: 테스트 실행 — 실패 확인**

```bash
pytest tests/test_throttled.py -v
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: src/executor/throttled.py 구현**

```python
import asyncio
import random
from collections.abc import Callable, Awaitable


class ThrottledExecutor:
    def __init__(self, max_concurrent: int = 2,
                 delay_between: float = 30.0,
                 jitter: float = 10.0):
        self.max_concurrent = max_concurrent
        self.delay_between = delay_between
        self.jitter = jitter

    async def run(
        self,
        accounts: list[str],
        worker_fn: Callable[[str], Awaitable[None]],
    ) -> dict[str, str]:
        semaphore = asyncio.Semaphore(self.max_concurrent)
        errors: dict[str, str] = {}

        async def _run_one(account_id: str):
            async with semaphore:
                try:
                    await worker_fn(account_id)
                except Exception as e:
                    errors[account_id] = str(e)

        tasks = []
        for i, account_id in enumerate(accounts):
            if i > 0:
                delay = self.delay_between + random.uniform(-self.jitter, self.jitter)
                await asyncio.sleep(max(0, delay))
            tasks.append(asyncio.create_task(_run_one(account_id)))

        await asyncio.gather(*tasks)
        return errors
```

- [ ] **Step 4: 테스트 실행 — 통과 확인**

```bash
pytest tests/test_throttled.py -v
```

Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add src/executor/throttled.py tests/test_throttled.py
git commit -m "feat: add throttled executor with concurrency and jitter control"
```

---

## Task 11: 로거

**Files:**
- Create: `src/logger/logger.py`

- [ ] **Step 1: src/logger/logger.py 구현**

```python
import logging
import os
from datetime import datetime

os.makedirs("logs", exist_ok=True)

_fmt = "%(asctime)s [%(levelname)s] %(name)s - %(message)s"
logging.basicConfig(
    level=logging.INFO,
    format=_fmt,
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(f"logs/{datetime.now().strftime('%Y-%m-%d')}.log",
                            encoding="utf-8"),
    ],
)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def log_account_result(account_id: str, success: bool, detail: str = "") -> None:
    logger = get_logger("account")
    level = logging.INFO if success else logging.ERROR
    msg = f"account={account_id} success={success}"
    if detail:
        msg += f" detail={detail}"
    logger.log(level, msg)


def log_critical_failure(total: int, failed: int) -> None:
    if total > 0 and (failed / total) >= 0.5:
        get_logger("critical").critical(
            f"CRITICAL: {failed}/{total} accounts failed (≥50%)"
        )
```

- [ ] **Step 2: Commit**

```bash
git add src/logger/logger.py
git commit -m "feat: add structured logger with critical failure detection"
```

---

## Task 12: 스케줄러

**Files:**
- Create: `src/scheduler/scheduler.py`

- [ ] **Step 1: src/scheduler/scheduler.py 구현**

```python
import asyncio
import os
from datetime import datetime, timedelta

import yaml
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from dotenv import load_dotenv

from src.executor.throttled import ThrottledExecutor
from src.logger.logger import get_logger, log_account_result, log_critical_failure
from src.output.sqlite import SQLiteAdapter
from src.pipeline.aggregator import aggregate_daily, aggregate_monthly, aggregate_yearly
from src.pipeline.normalizer import normalize
from src.pipeline.parser import parse_table
from src.pipeline.validator import validate
from src.scraper.collector import Collector, DataType
from src.scraper.login import login

load_dotenv()
logger = get_logger("scheduler")


def load_config(path: str = "config/config.yaml") -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def load_accounts(path: str = "config/accounts.yaml") -> list[dict]:
    with open(path) as f:
        data = yaml.safe_load(f)
    accounts = data["accounts"]
    for acc in accounts:
        env_key = f"{acc['id'].upper()}_PASSWORD"
        acc["password"] = os.environ.get(env_key, "")
    return accounts


def build_adapter(cfg: dict) -> SQLiteAdapter:
    path = cfg["output"]["path"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    adapter = SQLiteAdapter(path)
    adapter.setup()
    return adapter


async def run_historical(account: dict, adapter: SQLiteAdapter, cfg: dict) -> None:
    headless = cfg["scraper"].get("headless", True)
    playwright, context = await login(account["username"], account["password"], headless)
    try:
        collector = Collector(context, account["id"], account["username"],
                              account["password"], headless)
        html_map = await collector.collect_all_historical()
        for dtype_str, html in html_map.items():
            rows = parse_table(html)
            # Historical: 각 행이 하나의 시간 단위
            for row in rows:
                period = row.get("시간", row.get("일자", row.get("월", row.get("연도", "unknown"))))
                record = normalize([row], account_id=account["id"],
                                   data_type=dtype_str, period=period)
                record = validate(record)
                adapter.save(record)
        log_account_result(account["id"], True, "historical complete")
    finally:
        await context.close()
        await playwright.stop()


async def run_incremental(account: dict, adapter: SQLiteAdapter, cfg: dict) -> None:
    headless = cfg["scraper"].get("headless", True)
    playwright, context = await login(account["username"], account["password"], headless)
    today = datetime.now().strftime("%Y-%m-%d")
    try:
        collector = Collector(context, account["id"], account["username"],
                              account["password"], headless)
        html = await collector.collect_incremental()
        rows = parse_table(html)

        hourly_records = []
        for row in rows:
            period_val = row.get("시간", "unknown")
            period = f"{today} {period_val}"
            record = normalize([row], account_id=account["id"],
                               data_type="hourly", period=period)
            record = validate(record)
            adapter.save(record)
            hourly_records.append(record)

        # 집계 저장
        daily = aggregate_daily(hourly_records, account["id"], today)
        adapter.save(daily)

        month = datetime.now().strftime("%Y-%m")
        daily_records = adapter.query(account["id"], "daily")
        monthly = aggregate_monthly(
            [r for r in daily_records if r.period.startswith(month)],
            account["id"], month
        )
        adapter.save(monthly)

        year = datetime.now().strftime("%Y")
        monthly_records = adapter.query(account["id"], "monthly")
        yearly = aggregate_yearly(
            [r for r in monthly_records if r.period.startswith(year)],
            account["id"], year
        )
        adapter.save(yearly)

        log_account_result(account["id"], True, "incremental complete")
    finally:
        await context.close()
        await playwright.stop()


def build_scheduler(cfg: dict, accounts: list[dict], adapter: SQLiteAdapter) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()
    executor_cfg = cfg["executor"]
    executor = ThrottledExecutor(
        max_concurrent=executor_cfg["max_concurrent"],
        delay_between=executor_cfg["delay_between_seconds"],
        jitter=executor_cfg["jitter_seconds"],
    )
    run_mode = cfg["scheduler"]["run_mode"]

    async def job():
        logger.info(f"Job started: mode={run_mode}")
        account_ids = [a["id"] for a in accounts]
        account_map = {a["id"]: a for a in accounts}

        async def worker(account_id: str):
            acc = account_map[account_id]
            if run_mode == "historical":
                await run_historical(acc, adapter, cfg)
            else:
                await run_incremental(acc, adapter, cfg)

        errors = await executor.run(account_ids, worker)
        log_critical_failure(len(account_ids), len(errors))
        logger.info(f"Job done: {len(account_ids)-len(errors)}/{len(account_ids)} succeeded")

    if run_mode == "historical":
        scheduler.add_job(job, "date", run_date=datetime.now() + timedelta(seconds=2))
    else:
        runs = cfg["scheduler"].get("incremental_runs_per_day", 5)
        interval_minutes = int(24 * 60 / runs)
        scheduler.add_job(job, "interval", minutes=interval_minutes)

    return scheduler
```

- [ ] **Step 2: Commit**

```bash
git add src/scheduler/scheduler.py
git commit -m "feat: add APScheduler with historical and incremental modes"
```

---

## Task 13: REST API (FastAPI)

**Files:**
- Create: `src/output/api.py`
- Create: `tests/test_api.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
# tests/test_api.py
import pytest
import tempfile
from fastapi.testclient import TestClient
from src.models import DataRecord
from src.output.sqlite import SQLiteAdapter
from src.output.api import create_app

@pytest.fixture
def client(tmp_path):
    adapter = SQLiteAdapter(str(tmp_path / "test.db"))
    adapter.setup()
    r = DataRecord(account_id="acc1", data_type="hourly",
                   period="2026-04-28 14:00", kwh=100.0,
                   generation_hours=2.5, validation_status="passed",
                   completeness_score=100.0)
    adapter.save(r)
    app = create_app(adapter)
    return TestClient(app)

def test_get_all_accounts(client):
    res = client.get("/accounts")
    assert res.status_code == 200
    assert "acc1" in res.json()["accounts"]

def test_get_account_data(client):
    res = client.get("/accounts/acc1/data?data_type=hourly")
    assert res.status_code == 200
    data = res.json()
    assert len(data["records"]) == 1
    assert data["records"][0]["kwh"] == 100.0
    assert data["records"][0]["completeness_score"] == 100.0

def test_get_account_data_404(client):
    res = client.get("/accounts/nonexistent/data")
    assert res.status_code == 404

def test_export_csv(client):
    res = client.get("/accounts/acc1/export?data_type=hourly")
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    assert "acc1" in res.text
```

- [ ] **Step 2: 테스트 실행 — 실패 확인**

```bash
pytest tests/test_api.py -v
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: src/output/api.py 구현**

```python
import csv
import io
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from src.output.sqlite import SQLiteAdapter


def create_app(adapter: SQLiteAdapter) -> FastAPI:
    app = FastAPI(title="Hyosung PV Data API")

    @app.get("/accounts")
    def list_accounts():
        with __import__("sqlite3").connect(adapter.path) as conn:
            rows = conn.execute(
                "SELECT DISTINCT account_id FROM generation_data"
            ).fetchall()
        return {"accounts": [r[0] for r in rows]}

    @app.get("/accounts/{account_id}/data")
    def get_data(account_id: str, data_type: str | None = None,
                 period: str | None = None):
        records = adapter.query(account_id, data_type, period)
        if not records:
            raise HTTPException(status_code=404, detail="No data found")
        return {
            "account_id": account_id,
            "records": [
                {
                    "data_type": r.data_type,
                    "period": r.period,
                    "kwh": r.kwh,
                    "generation_hours": r.generation_hours,
                    "completeness_score": r.completeness_score,
                    "validation_status": r.validation_status,
                    "extra_fields": r.extra_fields,
                    "version": r.version,
                    "collected_at": r.collected_at.isoformat(),
                }
                for r in records
            ],
        }

    @app.get("/accounts/{account_id}/export")
    def export_csv(account_id: str, data_type: str | None = None):
        records = adapter.query(account_id, data_type)
        if not records:
            raise HTTPException(status_code=404, detail="No data found")

        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[
            "account_id", "data_type", "period", "kwh",
            "generation_hours", "completeness_score",
            "validation_status", "collected_at", "version",
        ])
        writer.writeheader()
        for r in records:
            writer.writerow({
                "account_id": r.account_id,
                "data_type": r.data_type,
                "period": r.period,
                "kwh": r.kwh,
                "generation_hours": r.generation_hours,
                "completeness_score": r.completeness_score,
                "validation_status": r.validation_status,
                "collected_at": r.collected_at.isoformat(),
                "version": r.version,
            })

        output.seek(0)
        filename = f"{account_id}_{data_type or 'all'}.csv"
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    return app
```

- [ ] **Step 4: 테스트 실행 — 통과 확인**

```bash
pytest tests/test_api.py -v
```

Expected: `4 passed`

- [ ] **Step 5: Commit**

```bash
git add src/output/api.py tests/test_api.py
git commit -m "feat: add FastAPI REST API with CSV export"
```

---

## Task 14: 진입점 (main.py)

**Files:**
- Create: `main.py`

- [ ] **Step 1: main.py 작성**

```python
import asyncio
from src.scheduler.scheduler import load_config, load_accounts, build_adapter, build_scheduler


def main():
    cfg = load_config()
    accounts = load_accounts()
    adapter = build_adapter(cfg)
    scheduler = build_scheduler(cfg, accounts, adapter)

    scheduler.start()
    print(f"[PV Scraper] Started. mode={cfg['scheduler']['run_mode']}, "
          f"accounts={len(accounts)}")

    try:
        asyncio.get_event_loop().run_forever()
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        print("[PV Scraper] Stopped.")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 전체 테스트 실행**

```bash
pytest tests/ -v
```

Expected: 모든 테스트 통과

- [ ] **Step 3: Commit**

```bash
git add main.py
git commit -m "feat: add main entry point"
```

---

## Task 15: 통합 검증 — 단일 계정 Historical 수집 실동

**실계정 테스트 전 체크리스트:**
- `.env`에 실제 비밀번호 입력
- `config/accounts.yaml`에 실계정 추가
- `config/config.yaml`의 `run_mode: historical`, `headless: false` 설정

- [ ] **Step 1: headless=false로 실행하여 브라우저 동작 확인**

```bash
python -c "
import asyncio
from src.scheduler.scheduler import load_config, load_accounts
from src.scraper.login import login
from src.scraper.collector import Collector

cfg = load_config()
accounts = load_accounts()
acc = accounts[0]

async def test():
    playwright, context = await login(acc['username'], acc['password'], headless=False)
    collector = Collector(context, acc['id'], acc['username'], acc['password'], False)
    html = await collector.collect_page(__import__('src.scraper.collector', fromlist=['DataType']).DataType.HOURLY)
    print('HTML length:', len(html))
    print('SUCCESS' if '<table' in html else 'WARNING: no table found')
    await context.close()
    await playwright.stop()

asyncio.run(test())
"
```

Expected: `HTML length: XXXXX` + `SUCCESS`

- [ ] **Step 2: 파서로 실제 데이터 확인**

```bash
python -c "
import asyncio
from src.scheduler.scheduler import load_config, load_accounts
from src.scraper.login import login
from src.scraper.collector import Collector, DataType
from src.pipeline.parser import parse_table

cfg = load_config()
accounts = load_accounts()
acc = accounts[0]

async def test():
    playwright, context = await login(acc['username'], acc['password'], headless=True)
    collector = Collector(context, acc['id'])
    html = await collector.collect_page(DataType.HOURLY)
    rows = parse_table(html)
    print(f'Parsed {len(rows)} rows')
    if rows:
        print('Columns:', list(rows[0].keys()))
        print('Sample row:', rows[0])
    await context.close()
    await playwright.stop()

asyncio.run(test())
"
```

Expected: 컬럼명 출력 및 샘플 데이터 확인 → 이 결과로 normalizer의 키워드 목록 보정 필요 시 `src/pipeline/normalizer.py`의 `KWH_COLUMN_KEYWORDS`, `HOURS_COLUMN_KEYWORDS` 업데이트

- [ ] **Step 3: 전체 흐름 실행 (historical, headless)**

```bash
python main.py
```

Expected: `[PV Scraper] Started. mode=historical, accounts=N` 출력 후 수집 진행

- [ ] **Step 4: DB 데이터 확인**

```bash
python -c "
import sqlite3, json
conn = sqlite3.connect('data/results.db')
rows = conn.execute('SELECT account_id, data_type, period, kwh, validation_status FROM generation_data LIMIT 10').fetchall()
for r in rows:
    print(r)
conn.close()
"
```

Expected: 수집된 데이터 행 출력

- [ ] **Step 5: API 서버 실행 및 확인**

```bash
uvicorn src.output.api:create_app --factory --reload
# 다른 터미널에서:
curl http://localhost:8000/accounts
curl http://localhost:8000/accounts/acc1/data?data_type=hourly
```

Expected: JSON 응답에 수집 데이터 포함

- [ ] **Step 6: incremental 모드로 전환**

`config/config.yaml` 수정:
```yaml
scheduler:
  run_mode: incremental
  incremental_runs_per_day: 5
```

```bash
python main.py
```

Expected: 약 4시간 48분 간격으로 시간별 데이터 수집 후 집계 진행

- [ ] **Step 7: Final commit**

```bash
git add -A
git commit -m "feat: integration verified — historical and incremental modes working"
```
