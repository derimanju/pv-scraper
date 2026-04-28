# HYOSUNG PV 발전 데이터 수집 시스템 설계

**작성일:** 2026-04-28  
**대상 사이트:** https://pv.hyosung.com  
**목적:** 다수 계정으로 태양광 발전 데이터를 주기적으로 수집, 정제하여 제3자에게 시각화 제공

---

## 1. 개요

효성 PV 모니터링 시스템(pv.hyosung.com)에서 여러 계정의 태양광 발전 데이터를 자동 수집한다. 수집된 데이터는 정확성과 완전성을 검증한 뒤, 제3자 시각화 및 제공용 API/대시보드로 노출한다.

**핵심 가치:** 언제 수집했는지보다 **누구의 데이터가 얼마나 정확하게 수집되었는가**가 우선이다.

---

## 2. 대상 사이트 분석

### 2.1 사이트 정보

| 항목 | 내용 |
|------|------|
| 서비스명 | HYOSUNG PV MONITORING SYSTEM (태양광 발전 IoT 플랫폼) |
| 프레임워크 | ASP.NET WebForms (.aspx) |
| 로그인 URL | `https://pv.hyosung.com/SrMain/SM010.aspx` |
| 로그인 방식 | HTTP POST, image 타입 submit 버튼 |
| CAPTCHA | 없음 (클라이언트 JS 검증만) |
| 세션 관리 | ASP.NET 쿠키 기반 |
| 안티스크래핑 | 미탐지 (단순 구조) |

### 2.2 로그인 폼 구조

```
POST https://pv.hyosung.com/SrMain/SM010.aspx

필드:
  Txt_1            : 아이디 (maxlength=12)
  Txt_2            : 비밀번호 (maxlength=12)
  __VIEWSTATE      : 매 페이지 로드마다 서버에서 새로 발급
  __VIEWSTATEGENERATOR : 고정값 (5329A822)
  __EVENTVALIDATION: 매 페이지 로드마다 서버에서 새로 발급
  imageField.x / imageField.y : 이미지 버튼 클릭 좌표
```

**중요:** `__VIEWSTATE`와 `__EVENTVALIDATION`은 매 GET 요청마다 새 값이 발급되므로 로그인 직전 반드시 추출해야 한다.

### 2.3 수집 대상 페이지

| 데이터 종류 | URL | 수집 주기 |
|------------|-----|---------|
| 시간별 발전데이터 | `/SrStMng/SSM010.aspx` | 1일 1회 |
| 일간 발전데이터 | `/SrStMng/SSM030.aspx` | 1일 1회 |
| 월간 발전데이터 | `/SrStMng/SSM050.aspx` | 1일 1회 |
| 연간 발전데이터 | `/SrStMng/SSM055.aspx` | 1일 1회 |

미인증 접근 시 로그인 페이지(`SM010.aspx`)로 리다이렉트됨.

---

## 3. 전체 아키텍처

```
┌─────────────────────────────────────────────────┐
│                  Scheduler                      │
│       (APScheduler, 6~24시간 간격 설정)          │
└──────────────────────┬──────────────────────────┘
                       │ 주기 트리거
          ┌────────────▼────────────┐
          │    Account Registry     │  ← accounts.yaml
          │  account_1, account_2.. │  (계정 목록 + 실행 상태 관리)
          └────────────┬────────────┘
                       │ 계정 목록 Task Queue 투입
          ┌────────────▼────────────┐
          │   Throttled Executor    │  ← 핵심 제어 레이어
          │  max_concurrent: 2      │
          │  delay_between: 30s     │
          │  jitter: ±10s           │
          └────┬──────┬─────────────┘
               │      │  (최대 N개 동시 실행)
    ┌──────────▼┐  ┌──▼────────┐
    │  Worker 1 │  │  Worker 2 │  ... Worker N
    │ (Browser  │  │ (Browser  │  ← 계정당 독립 브라우저 컨텍스트
    │  Context) │  │  Context) │
    └──────┬────┘  └─────┬─────┘
           └──────┬───────┘
                  │ 수집 데이터
     ┌────────────▼────────────────────┐
     │          Data Pipeline          │
     │  Parser → Validator → Normalizer│
     └────────────┬────────────────────┘
                  │
     ┌────────────▼────────────────────┐
     │         Subject Store           │  ← SQLite (초기)
     │   (계정 중심 데이터 저장)        │
     └────────────┬────────────────────┘
                  │
     ┌────────────▼────────────────────┐
     │        Delivery Layer           │
     │  REST API / 대시보드 / Export   │  ← 제3자 제공
     └─────────────────────────────────┘
```

---

## 4. Throttled Executor — 서버 부하 방지

모든 계정이 동일 사이트에서 동일 작업을 수행하므로, 대상 서버 과부하를 방지하는 것이 핵심 설계 원칙이다.

### 4.1 제어 메커니즘

| 메커니즘 | 설정값 | 설명 |
|---------|--------|------|
| `max_concurrent` | 2 | 동시에 실행하는 Worker 최대 수 |
| `delay_between` | 30초 | 새 Worker 시작 간격 (고정) |
| `jitter` | ±10초 | 추가 랜덤 딜레이 (패턴 분산) |

### 4.2 실행 흐름 예시 (계정 5개)

```
0초    → acc1 시작
30~40초 → acc2 시작  (acc1 진행 중)
acc1 완료 → acc3 시작 (슬롯 확보 즉시)
acc2 완료 → acc4 시작
acc3 완료 → acc5 시작
```

서버 입장에서는 사람이 순차적으로 접속하는 것처럼 보인다.

---

## 5. Worker 실행 흐름 (계정당)

```
1. GET SM010.aspx
   → __VIEWSTATE, __EVENTVALIDATION 추출

2. POST SM010.aspx (로그인)
   → Txt_1, Txt_2, hidden fields, imageField 좌표 전송
   → 세션 쿠키 획득

3. GET SSM010.aspx (시간별 데이터)
   → 날짜 선택 (필요 시 ASP.NET postback)
   → 테이블 전체 파싱

4. GET SSM030.aspx (일간 데이터) → 파싱

5. GET SSM050.aspx (월간 데이터) → 파싱

6. GET SSM055.aspx (연간 데이터) → 파싱

7. Data Pipeline 전달 후 브라우저 컨텍스트 종료
```

**세션 만료 처리:** 4개 페이지 수집 중 세션 만료 감지 시 자동 재로그인 후 해당 페이지부터 재시도.

---

## 6. 데이터 파이프라인

### 6.1 Parser → Validator → Normalizer

```
Raw HTML (테이블)
    ↓ Parser (BeautifulSoup)
    필드 추출: kwh, 발전시간, 기타 모든 컬럼
    ↓ Validator
    - 필수 필드 누락 여부 검사
    - 이상값 탐지 (음수 kWh, 비정상 발전시간 등)
    - completeness_score 산정
    ↓ Normalizer
    - 계정간 데이터 형식 통일
    - 숫자 파싱 (쉼표 제거, 단위 정규화)
```

### 6.2 데이터 모델 (Subject Store)

| 필드 | 타입 | 설명 |
|------|------|------|
| `account_id` | TEXT | 계정 식별자 |
| `data_type` | TEXT | hourly / daily / monthly / yearly |
| `period` | TEXT | 데이터 기간 (예: "2026-04-28 14:00") |
| `kwh` | REAL | 생산량(kWh) |
| `generation_hours` | REAL | 발전시간 |
| `extra_fields` | JSON | 페이지 내 기타 모든 컬럼 |
| `completeness_score` | REAL | 수집 완전성 % |
| `validation_status` | TEXT | passed / partial / failed |
| `collected_at` | DATETIME | 수집 시각 (참고용) |
| `version` | INTEGER | 동일 기간 재수집 시 이력 관리 |

---

## 7. 에러 처리

| 실패 유형 | 처리 방식 |
|---------|---------|
| 로그인 실패 | 최대 3회 재시도 (exponential backoff: 1→2→4초) |
| 페이지 로딩 실패 | 재시도 후 `partial` 기록 |
| 세션 만료 | 자동 재로그인 후 해당 페이지 재시도 |
| 파싱 오류 | `validation_status: failed` 기록, 다음 페이지 진행 |
| 전체 계정 50% 이상 실패 | `CRITICAL` 로그 + 선택적 알림 발송 |

**격리 원칙:** 특정 계정/페이지 실패는 해당 Worker만 중단, 나머지 계속 진행.

**재시도 전략:** Exponential backoff — 1초 → 2초 → 4초, 최대 3회.

---

## 8. Delivery Layer (제3자 제공)

| 방식 | 설명 |
|------|------|
| REST API | 외부 시스템이 계정별 데이터 직접 조회 |
| 시각화 대시보드 | 계정별 발전량 현황, completeness_score 포함 |
| Excel/CSV Export | 제3자 요청 시 즉시 제공 |

모든 제공 데이터에 `completeness_score`와 `validation_status`를 함께 노출하여 신뢰도를 명시한다.

---

## 9. 프로젝트 구조

```
hyosung-pv-scraper/
├── config/
│   ├── config.yaml          # 실행 주기, 동시 실행 수, throttle 설정
│   └── accounts.yaml        # 계정 목록 (비밀번호는 .env 참조)
├── src/
│   ├── scheduler/
│   │   └── scheduler.py     # APScheduler 주기 실행
│   ├── executor/
│   │   └── throttled.py     # max_concurrent, delay, jitter 제어
│   ├── scraper/
│   │   ├── login.py         # ASP.NET 로그인 (VIEWSTATE 추출 포함)
│   │   └── collector.py     # 4개 데이터 페이지 수집
│   ├── pipeline/
│   │   ├── parser.py        # HTML 테이블 파싱
│   │   ├── validator.py     # 완전성 검사, 이상값 탐지
│   │   └── normalizer.py    # 형식 통일, 숫자 정규화
│   ├── output/
│   │   ├── base.py          # Output Adapter 인터페이스
│   │   ├── sqlite.py        # SQLite 저장 (초기)
│   │   └── api.py           # REST API 엔드포인트
│   └── logger/
│       └── logger.py        # 계정별 로그, 성공률 집계
├── dashboard/               # 시각화 대시보드 (2단계)
├── data/                    # SQLite DB
├── logs/                    # 실행 로그
├── .env                     # 계정 비밀번호, DB 경로 등 민감 정보
├── .gitignore               # .env, accounts.yaml 제외
└── main.py                  # 진입점
```

### 설정 파일 예시

```yaml
# config.yaml
scheduler:
  interval_hours: 6

executor:
  max_concurrent: 2
  delay_between_seconds: 30
  jitter_seconds: 10

output:
  type: sqlite
  path: ./data/results.db
```

```yaml
# accounts.yaml
accounts:
  - id: acc1
    username: user001
  - id: acc2
    username: user002
```

```env
# .env
ACC1_PASSWORD=...
ACC2_PASSWORD=...
```

---

## 10. 수집 전략 — 초기 vs 정기

### 초기 실행 (최초 1회)
- 4개 페이지(시간별/일간/월간/연간) 전체 이력 수집
- 사이트에서 제공하는 가장 오래된 데이터부터 현재까지 전부 수집
- `run_mode: historical` 플래그로 구분

### 정기 실행 (이후 매일, 하루 5회)
- **SSM010(시간별)만** 당일 데이터 수집, 하루 5회 반복 실행
- 수집 간격: 24시간 ÷ 5회 = 약 4시간 48분 간격 (설정 가능)
- 일간/월간/연간은 사이트에서 직접 수집하지 않고 **수집된 시간별 데이터를 집계하여 산출**
  - 일간: 당일 시간별 합산
  - 월간: 해당 월 일별 합산
  - 연간: 해당 연도 월별 합산
- `run_mode: incremental` 플래그로 구분

```yaml
# config.yaml 추가
run_mode: incremental       # historical (최초) | incremental (정기)
incremental_runs_per_day: 5 # 하루 수집 횟수 (기본값: 5)
```

**장점:**
- 정기 실행 시 사이트 접근 횟수 75% 감소 (4페이지 → 1페이지)
- 하루 5회 수집으로 실시간에 가까운 당일 발전량 추적 가능
- 서버 부하 추가 절감
- 집계 데이터의 일관성 보장 (단일 소스에서 파생)

---

## 12. 기술 스택

| 역할 | 기술 |
|------|------|
| 브라우저 자동화 | Python + Playwright |
| 스케줄링 | APScheduler |
| HTML 파싱 | BeautifulSoup4 |
| 데이터 저장 | SQLite → PostgreSQL (추후) |
| API 제공 | FastAPI |
| 대시보드 | 2단계에서 결정 |

---

## 13. 구현 단계

| 단계 | 내용 |
|------|------|
| 1단계 | 로그인 + 단일 계정 Historical 전체 이력 수집 검증 |
| 2단계 | 멀티 계정 + Throttled Executor |
| 3단계 | Incremental 모드 (시간별 수집 → 집계 파이프라인) |
| 4단계 | Data Pipeline (검증, 정제, 저장) |
| 5단계 | REST API + 대시보드 |
| 6단계 | 서버 배포 (로컬 → 클라우드) |
