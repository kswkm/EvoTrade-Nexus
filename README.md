# EvoTrade-Nexus

**시점 일관성(PIT)을 보장하는 데이터 기반 AI 퀀트 투자 시스템**

EvoTrade-Nexus는 미국 주식 시장 데이터를 수집하고 분석하여 자산의 특성을 파악하고, 투자 전략과 포트폴리오를 구성하는 것을 목표로 하는 퀀트 투자 시스템입니다.

현재는 안정적인 데이터 수집 및 저장 기반을 구축하는 단계입니다. 특히 과거 특정 시점에 실제로 이용할 수 있었던 데이터만 분석에 활용하도록 설계하여 미래 데이터 참조(Look-ahead Bias)를 방지하고, 투자 판단의 재현성과 신뢰성을 확보하는 데 중점을 둡니다.

초기에는 Alpaca Paper Trading을 이용해 전략을 검증하며, 실제 자금이 사용되는 주문은 현재 지원하지 않습니다.

---

## 1. 프로젝트 목표

- **데이터 수집:** 미국 주식 시장 가격 및 기업 재무 데이터 수집
- **시점 일관성:** 데이터가 실제로 공개·수집된 시점을 기준으로 과거 투자 판단 재현
- **자산 분석:** 가격 및 재무 데이터를 활용한 투자 특성 분석
- **자산 분류:** 자산 유형, 산업, 규모, 투자 스타일 등에 따른 분류
- **전략 생성:** 데이터 기반 투자 전략 수립 및 평가
- **포트폴리오 최적화:** 투자 목표와 위험 수준에 따른 자산 비중 산출
- **위험 관리:** 주문 전 위험 검증 및 안전한 실행 환경 구축
- **자동화:** 향후 n8n을 활용한 데이터 수집, 분석, 알림 및 투자 프로세스 자동화

## 2. 시스템 아키텍처

```text
              [ 데이터 수집 ]
                     |
          +----------+----------+
          |                     |
     시장 가격 데이터       기업 재무 데이터
       (Alpaca 등)          (SEC EDGAR)
          |                     |
          +----------+----------+
                     |
              [ 데이터 저장 ]
                     |
          +----------+----------+
          |                     |
      Market Data          Fundamental Data
          |                     |
          +----------+----------+
                     |
             [ Feature Engineering ]
                     |
              [ 자산 분류 및 분석 ]
                     |
              [ 투자 전략 엔진 ]
                     |
              [ 포트폴리오 최적화 ]
                     |
                [ 위험 검증 ]
                     |
             [ Paper Trading ]
                     |
              [ 성과 분석 및 기록 ]
                     |
             [ n8n 자동화 연계 ]
```

※ 위 구조는 최종 목표 아키텍처이며, 모든 구성 요소가 현재 구현된 상태는 아닙니다.

## 3. 현재 구현 현황

### Stage 1. 거래 안전성 기반

- Alpaca Paper Trading 전용 실행 환경 제한
- 실거래 API URL 차단
- 계좌 및 보유 자산 검증
- 주문 전 위험 검증
- 허위 잔고 및 가상 시세 생성 방지
- 주문 결과 불확실성 처리
- `SUBMISSION_UNKNOWN` 및 `RECONCILIATION_REQUIRED` 상태 관리
- `/health`, `/ready` 상태 확인 분리

### Stage 2-1. 데이터베이스 마이그레이션 기반

- Alembic 마이그레이션 구조 구축
- 기존 데이터베이스 스키마 기준선 설정
- 모델과 데이터베이스 스키마 검증
- 애플리케이션 시작 시 무분별한 `create_all()` 실행 제거
- 기존 데이터베이스 보호

### Stage 2-2. Assets / Market Data

- 자산 고유 식별자 관리
- 외부 데이터 제공자의 자산 식별자 관리
- 티커 변경 이력 관리
- 시장 가격 데이터 저장
- 가격 데이터 수정 및 버전 관리
- 데이터 수정 이력 추적
- PIT(시점 일관성) 조회 지원

### Stage 2-3A. Price Features

- Momentum 3개월 / 6개월 / 12개월
- 252거래일 기준 연율화 변동성
- 20거래일 평균 거래량
- Feature 정의 및 실행 이력 관리
- Feature 입력 데이터 버전 추적
- 데이터 부족 시 NULL 및 상태 코드 기록
- 과거 시점 기준 데이터 조회

### Stage 2-3B. Fundamental Data / SEC EDGAR

**1) Fundamental Database**

- 기업 식별 정보(CIK) 관리
- 기업과 자산 간 연결 관계 관리
- 재무 관측값(Observation) 저장
- 재무 데이터 수집 실행 이력 관리
- 재무 데이터 버전 및 수정 이력 관리
- Feature와 원본 재무 데이터 간 연결 관계 관리

**2) SEC Collection Store**

- 원본 데이터 저장
- SHA-256 기반 콘텐츠 식별 및 중복 방지
- Payload Manifest 관리
- 수집 실행 및 이벤트 이력 관리
- Observation과 원본 Payload 연결
- 수집 결과의 멱등성 보장
- 데이터 무결성 검증

**3) SEC EDGAR Client**

- SEC 허용 도메인 제한
- HTTP 요청 및 응답 검증
- 리다이렉션 차단
- 요청 속도 제한
- 제한된 재시도 및 대기 정책
- 응답 원본 바이트 보존

**4) SEC Collector**

- CIK 및 티커 식별
- 기업 Submissions 데이터 수집
- Company Facts 데이터 수집
- 10-K, 10-Q 및 수정 보고서 수집 범위 제한
- 수집 결과 및 체크포인트 관리
- 중단된 수집 작업의 복구 지원

※ 현재 SEC 수집 기능은 MockTransport 기반 테스트로 검증했습니다. 실제 SEC 서버에 요청하는 운영 검증은 아직 수행하지 않았습니다.

## 4. 향후 개발 계획

| 단계 | 개발 내용 | 주요 목표 |
|---|---|---|
| Stage 2-3C | XBRL 정규화 및 Fundamental Features | 재무 데이터 표준화 및 시점 일관성 확보 |
| Stage 3 | Asset Classification | 자산 특성 및 투자 유형 분류 |
| Stage 4 | Quant Strategy Engine | 투자 전략 생성 및 평가 |
| Stage 5 | Portfolio Optimization | 자산별 최적 투자 비중 산출 |
| Stage 6 | Backtesting | 과거 데이터 기반 전략 검증 |
| Stage 7 | Risk Management | 포트폴리오 및 주문 위험 검증 |
| Stage 8 | Paper Execution | Alpaca Paper Trading 연동 |
| Stage 9 | Automation | n8n 기반 자동화 및 알림 |
| Stage 10 | Toss Adapter | 토스 주문 어댑터의 드라이런 검증 |

※ 위 단계는 개발 계획이며, 실제 구현 및 검증 상태에 따라 변경될 수 있습니다.

## 5. 데이터 시점 일관성(PIT)

EvoTrade-Nexus의 핵심 설계 원칙 중 하나는 Point-in-Time(PIT) 데이터 관리입니다.

과거의 투자 전략을 검증할 때 현재 시점에서 확인할 수 있는 데이터를 과거에도 알 수 있었던 것처럼 사용하는 오류를 방지해야 합니다.

이를 위해 다음 정보를 구분하여 관리합니다.

- `bar_at`: 시장 데이터가 나타내는 시점
- `available_at`: 데이터가 시스템에서 이용 가능해진 시점
- `collected_at`: 데이터 수집 시점
- `fiscal_period`: 재무 데이터가 나타내는 회계 기간
- `filing_date`: 기업의 공시 제출 관련 날짜
- `revision`: 데이터 수정 버전

과거 시점의 분석에서는 해당 기준 시점 이전에 이용 가능했던 데이터만 사용하도록 설계합니다.

## 6. 안전성 및 데이터 무결성 원칙

- 초기 거래 환경은 Alpaca Paper Trading으로 제한합니다.
- 실거래 API 및 주문은 현재 지원하지 않습니다.
- 검증되지 않은 계좌 잔고나 보유 자산을 임의로 생성하지 않습니다.
- 실제로 수집하지 않은 시장 데이터를 생성하지 않습니다.
- 불확실한 주문 결과를 자동으로 재전송하지 않습니다.
- 데이터 수집 실패와 저장 실패를 명시적으로 기록합니다.
- 데이터 수정 이력은 추적할 수 있도록 관리합니다.
- PIT 기준을 충족하지 못한 데이터는 투자 판단에 사용하지 않습니다.
- 데이터베이스 마이그레이션은 명시적으로 관리합니다.

## 7. 기술 스택

| 영역 | 기술 |
|---|---|
| Backend | Python, FastAPI |
| Database | PostgreSQL 16 |
| ORM | SQLAlchemy |
| Migration | Alembic |
| Database Driver | psycopg 3 |
| Testing | pytest |
| Market Data / Paper Trading | Alpaca |
| Fundamental Data | SEC EDGAR |
| Raw Data Integrity | SHA-256 |
| Workflow Automation (계획) | n8n |
| Future Brokerage Adapter (계획) | Toss |

## 8. 개발 환경 설정

### 요구 사항

- Python 3.13
- PostgreSQL 16
- Git

### 프로젝트 복제

```bash
git clone https://github.com/kswkm/EvoTrade-Nexus.git
cd EvoTrade-Nexus
```

### 가상환경 생성

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 패키지 설치

```powershell
python -m pip install -r requirements.txt
```

### 환경 변수 설정

`.env.example`을 기준으로 환경 변수를 구성합니다.

실제 운영 환경에서는 DB 접속 정보와 API 인증 정보를 안전하게 관리해야 합니다.

### 데이터베이스 마이그레이션

```powershell
alembic upgrade head
```

주의: 기존 데이터베이스에 명령을 실행하기 전에 대상 DB와 마이그레이션 상태를 반드시 확인해야 합니다. 개발 및 테스트 DB를 분리하여 사용합니다.

## 9. SEC 데이터 수집 운영 설정

실제 SEC 요청을 활성화하기 전 다음 설정이 필요합니다.

| 환경 변수 | 설명 |
|---|---|
| `SEC_USER_AGENT` | SEC 정책에 맞는 식별 가능한 User-Agent |
| `SEC_APPROVED_CIKS` | 수집이 명시적으로 승인된 CIK 목록 |
| `SEC_RAW_PAYLOAD_ROOT` | 영구 원본 데이터 저장 경로 |
| `SEC_RAW_PAYLOAD_MAX_BYTES` | 원본 데이터 저장 용량 제한 |
| `SEC_RETRY_AFTER_MAX_SECONDS` | Retry-After 최대 허용 시간 |

현재는 실제 SEC 요청을 수행하지 않았으며, 운영용 User-Agent, 승인 CIK, 영구 저장 경로 및 백업 정책 등의 준비가 필요합니다.

## 10. 테스트 및 검증

현재 확인된 전체 테스트 결과:

```text
150 passed, 1 warning
```

- PostgreSQL 16.16 기반 통합 테스트
- Alembic 마이그레이션 검증
- 데이터베이스 무결성 검증
- 가격 데이터 및 PIT 조회 테스트
- Fundamental 데이터 저장 테스트
- SEC Client 및 Collector MockTransport 테스트
- Raw Payload 저장 및 해시 검증 테스트

※ 위 결과는 현재 구현 단계의 테스트 결과이며, 실제 SEC 서버 연동이나 실거래 환경 검증을 의미하지 않습니다.

## 11. 프로젝트 디렉터리

```text
EvoTrade-Nexus/
├── .github/
├── alembic/
├── app/
├── docs/
├── nginx/
├── scripts/
├── tests/
├── requirements.txt
├── alembic.ini
└── README.md
```

※ 세부 모듈 구성은 실제 프로젝트 디렉터리를 기준으로 확인합니다.

---

## License

프로젝트의 라이선스 정책은 별도 명시된 라이선스 파일을 기준으로 합니다.
