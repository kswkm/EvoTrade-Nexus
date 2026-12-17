# Stage 2-3C-5D — Registry v1 Integrity Remediation Design

## 0. 범위, 상태 정의 및 전제

이 문서는 [Registry v1 무결성 감사](./SEC_FUNDAMENTAL_REGISTRY_V1_INTEGRITY_AUDIT.md)의
6개 위험에 대한 코드 경로, 책임 경계, 구현 순서 및 검증 설계를 기록한다.
이번 단계는 소스와 기존 설계 문서만 조사했으며 Python/ORM, Alembic, DB,
테스트, 네트워크, 승인 또는 Snapshot 상태는 변경하지 않았다.

상태는 감사한 소스/테스트에 한정한다.

- **VERIFIED**: 해당 코드 선언 또는 제어 흐름을 소스에서 확인했다.
- **PARTIALLY_VERIFIED**: 일부 경로는 확인했으나 다른 계층, 동시성 또는 실제 DB는 미검증이다.
- **NOT_VERIFIED**: 소스만으로 사실을 확정할 수 없다.
- **RISK**: 실행 가능하거나 향후 fail-closed 해제 시 노출되는 무결성 공백이다.
- **BLOCKED**: 현재 코드가 경로를 의도적으로 거부한다.

PostgreSQL catalog, 데이터, 권한, trigger 설치 여부는 확인하지 않았다. 기존 Stage
2-3C-5B의 전체 테스트 통과 주장은 재실행하지 않았다. 모든 구현 제안은 기존
0007을 수정하지 않고 그 뒤에 새 forward-only Alembic revision을 추가하는 전제다.

### 확인에 사용한 기준 파일

- [0007 Registry migration](../alembic/versions/0007_fundamental_metric_registry.py)
- [0004 Fundamental migration](../alembic/versions/0004_fundamental_data.py)
- [SQLAlchemy models](../app/db/models.py)
- [Registry Repository](../app/services/fundamental_metric_registry_repository.py)
- [Fundamental Repository](../app/services/fundamental_repository.py)
- [Registry PostgreSQL tests](../tests/test_fundamental_metric_registry_postgres.py)
- [Fundamental Repository tests](../tests/test_fundamental_repository.py)
- [Registry implementation freeze](./SEC_FUNDAMENTAL_REGISTRY_V1_IMPLEMENTATION_FREEZE.md)

## P0-1. Approval 취소와 Revocation

**종합 상태: RISK / BLOCKED.** 데이터 모델에는 `REVOKE_APPROVAL`이 있지만 승인
기록과 Registry 실행은 현재 fail-closed다. 차단 해제 전에는 유효 승인 해석을
단일화해야 한다.

### 1. 현재 구현 위치

- `RegistryApprovalRecord`와 `registry_approvals`는
  `target_kind`, `decision`, 대상 버전/멤버십, `effective_from/until`,
  `supersedes_approval_id`, 결정 시각, idempotency key 및 decision digest를 둔다.
  `decision` CHECK는 `REVOKE_APPROVAL`을 허용한다. 단, supersedes FK는 자기
  테이블의 ID만 확인하며 target 동일성, 단일 후속 결정, 승인 취소 의미는 검사하지
  않는다. [모델](../app/db/models.py#L847),
  [migration](../alembic/versions/0007_fundamental_metric_registry.py#L225)
- `record_approval()`는 trusted authority가 없으면 항상 예외를 발생시키며 DB
  trigger도 Approval INSERT를 거부한다. **BLOCKED**.
  [Repository](../app/services/fundamental_metric_registry_repository.py#L48),
  [deny trigger](../alembic/versions/0007_fundamental_metric_registry.py#L439)
- 승인 projection은 `APPROVED` membership에 해당 Snapshot/Metric의 APPROVE
  row와 `effective_from`이 있는지 검사한다. Run metric trigger는 유효기간이
  `data_cutoff_at`을 포함하는 APPROVE row가 하나라도 있는지 조회하며 REVOKE 또는
  supersedes chain을 계산하지 않는다.
  [projection trigger](../alembic/versions/0007_fundamental_metric_registry.py#L484),
  [Run approval 조회](../alembic/versions/0007_fundamental_metric_registry.py#L741)

### 2. 실제 문제가 발생할 수 있는 경로

- 승인된 Membership에 REVOKE_APPROVAL을 append해도 과거 APPROVE가 cutoff 시점에
  유효하면 기존 EXISTS 조건을 계속 만족할 수 있다. 새 Run에서 취소가 무시될 수
  있다.
- membership의 `(snapshot_id, metric_key)`는 Snapshot에 묶여 있다. 취소된 승인은
  그 Snapshot의 membership 승인이다. 같은 Snapshot/Metric 승인 상태를 바꾸어
  저장하는 대신, 결정 event의 정확한 target과 시점으로 승인 여부를 계산해야 한다.
- 승인 유효기간과 취소 시각은 서로 다른 의미를 가진다. `effective_until`을
  소급 수정하는 방식은 승인 event 불변성과 감사 이력을 깨뜨린다.
- Run validator가 승인 여부를 `data_cutoff_at` 하나로 판정하면 과거 cutoff로
  backfill 하는 새 실행이 현재 취소된 승인까지 통과할 수 있다. `started_at`은
  요청/클라이언트가 제공할 수 있으므로 취소 이후 실행 여부를 증명하는 신뢰
  가능한 등록 시각으로 그대로 간주해서는 안 된다.
- 이미 저장된 Feature Run, input manifest, output은 취소가 발생해도 변경하거나
  삭제하지 않는다. 다만 취소 후 동일 계산을 새 replay로 실행하는 것은 기존 결과를
  읽는 것과 다르다.

### 3. 현재 DB 제약조건이 방지하는 부분

- target shape, decision enum, approval interval의 시작/끝 순서, 승인 날짜의
  소급근거 형식, actor 필수값, superseded approval FK, idempotency key 중복은
  검사한다.
- 승인 INSERT 자체가 차단되어 신규 approval/revoke를 DB에서 기록할 수 없다.
- **방지하지 않는 부분:** REVOKE가 APPROVE를 대체하는지, 후속 결정의 target이
  이전 결정과 동일한지, 하나의 결정에 여러 후속 event가 분기되는지, effective
  time 이후 Run이 차단되는지는 제약으로 보장하지 않는다.

### 4. Repository 또는 Service에서 추가 검증할 부분

- 인증 주체/role/action/대상 범위를 검증한 다음 exact approval target에 대한
  append-only 결정 event를 기록한다. 클라이언트가 보낸 reviewer identity나
  `decided_at`을 authority 검증 없이 신뢰하지 않는다.
- 모든 approval 소비자는 같은 resolver를 사용한다. resolver는 승인 target,
  superseded chain, `decision`, 기록 순서, `[effective_from, effective_until)`
  을 함께 판단하고 “현재 유효 결정”을 산출한다.
- 두 시각을 분리한다.
  1. **Data applicability time:** Observation/Metric/Policy의 validity를
     `FeatureRun.data_cutoff_at`에 대해 검사한다.
  2. **Execution authorization time:** 새로운 계산을 실제 등록할 때 승인
     revocation이 이미 유효한지 DB가 신뢰하는 Run registration timestamp로
     검사한다.
- 취소 뒤 과거 Run은 immutable historical result로 조회/감사할 수 있다. 취소 뒤
  새 계산 및 replay는 기본 거부한다. 조직의 명시적 예외 정책이 생기기 전까지
  재실행은 허용하지 않는다. 기존 Run의 manifest/output을 확인하는 것은 재실행이
  아니다.
- Run 시작과 승인 취소를 같은 target lock으로 직렬화한다. application check만
  하고 잠금을 사용하지 않으면 검증 직후 revoke되는 race가 남는다.

### 5. DB Trigger 또는 Constraint로 보호할 부분

- 신규 migration에서 `supersedes_approval_id`가 같은 `target_kind` 및 같은 exact
  target의 이전 결정인지 확인하는 append-only event validation trigger를 둔다.
- 한 결정당 허용되는 후속 결정 수와 chain의 fork/cycle을 방지한다. 모델을
  유지한다면 predecessor를 단일 후속만 갖도록 partial UNIQUE를 고려한다. target별
  결정 history 조회 index도 둔다.
- REVOKE는 특정 APPROVE를 대체하는 event로만 허용하고, 취소가 효력을 갖는
  `effective_from`을 명시한다. 그 instant 이후 승인으로 취급하지 않는다.
  취소일은 결정 시점보다 앞설 수 없으며, 소급 취소는 기존 retroactive
  authorization/evidence gate와 별도의 명시 정책을 통과해야 한다.
- Run registration trigger와 Approval append trigger가 같은 stable target row를
  잠그고, 동일한 as-of resolver 규칙을 적용한다. 잠금 후의 serialization order가
  Run 등록과 취소 중 어느 것이 먼저 확정됐는지 결정한다.
- `REVOKE_APPROVAL`과 기존 Approval의 관측 시각/적용시각은 별도 필드 또는 의미가
  명확한 typed event로 표현한다. 기존 `effective_until`을 UPDATE하지 않는다.

### 6. 필요한 테스트 시나리오

- APPROVE → REVOKE 후 취소 전/정각/취소 후의 half-open 경계에서 새 Run이 기대대로
  허용/거부되는지.
- 다른 Metric, Mapping, Policy 또는 Snapshot Membership의 approval ID를
  supersede하려는 시도와 같은 target chain fork를 거부하는지.
- approval 기간 만료, 예약 취소, 승인 전 취소 및 명시적으로 허용되지 않은
  소급 취소를 구분하는지.
- 동일 target에서 Run 등록과 REVOKE를 동시 실행해 최종 직렬 순서가 결정되며,
  취소가 commit된 이후 등록되는 계산이 통과하지 않는지.
- 취소 이전 저장 Run/manifest/output이 변하지 않고 조회 가능한지.
- 취소 이후 새 replay가 기본 거부되는지; replay 정책 예외 도입 시 별도 authority와
  격리된 결과 상태가 필요한지.

### 7. 기존 데이터와 호환성

- 기존 Approval/Run row는 변환하거나 삭제하지 않는다. 신규 resolver는 migration
  이전 approval history를 기존 `decision` 및 유효기간으로 읽을 수 있어야 한다.
- 데이터 변경 없이 기존 Price-only Run과 `registry_snapshot_id IS NULL` 경로를
  보존한다.
- 기존 APPROVE row가 이미 있을 경우 supersedes chain이 없는 초기 승인으로
  해석하는 back-compatible 규칙이 필요하다. 실제 row 존재 여부는 **NOT_VERIFIED**.
- 기존 Run은 새로 계산하지 않으며 `replay_of_run_id`와 input manifest를 변경하지
  않는다.

### 8. 수정 위험도

**높음.** 승인의 효력은 cutoff와 현재 execution time을 함께 정의해야 하고, 기존
Approval 이력 해석 및 동시 Run/revoke 순서가 모두 바뀐다. 운영 authority 및
소급 취소 정책이 합의되기 전 승인 write gate를 열면 안 된다.

### 9. 권장 구현 순서

1. 조직 authority, 승인 취소의 effective time, 소급 취소, 과거 Run의 replay 정책을
   결정한다.
2. exact target chain과 resolver 계약을 확정한다.
3. 새 migration에서 chain/target/인덱스 및 DB 직렬화 보호를 추가한다.
4. Repository의 trusted authority 및 동일 resolver 기반 검증을 구현한다.
5. PostgreSQL negative/positive/boundary/concurrency 테스트를 통과시킨다.
6. 별도 governance 승인을 받은 뒤에만 Approval write gate를 검토한다.

## P0-2. Snapshot terminal revocation

**종합 상태: RISK / BLOCKED.** Lifecycle INSERT가 막혀 실제 상태 변경은 차단되어
있다. 이 차단만 제거하면 REVOKED terminality, 동시 전이 및 replay 간 제약이
부족하다.

### 1. 현재 구현 위치

- Lifecycle event는 `ACTIVATE`, `SUPERSEDE`, `REVOKE`, `REACTIVATE`를 허용한다.
  상태 row는 없으며 event history로 상태를 계산한다.
  [모델](../app/db/models.py#L979),
  [migration](../alembic/versions/0007_fundamental_metric_registry.py#L283)
- `registry_snapshot_is_active()`는 `recorded_at DESC, id DESC`에서 마지막 event를
  읽고 `ACTIVATE` 또는 `REACTIVATE`면 active로 반환한다. `REVOKE` 이후의
  `REACTIVATE`를 막는 전이 검증은 없다.
  [active resolver](../alembic/versions/0007_fundamental_metric_registry.py#L535)
- Lifecycle append는 Repository에서 거부되고 DB INSERT trigger도 거부한다.
  **BLOCKED**. [Repository](../app/services/fundamental_metric_registry_repository.py#L56),
  [migration](../alembic/versions/0007_fundamental_metric_registry.py#L452)
- Feature Run insertion trigger는 Snapshot active 여부를 확인한다. Superseded
  Snapshot에 대한 replay는 일부 허용하지만, `feature_run_registry_metrics` insertion
  trigger는 항상 Snapshot active를 요구한다. 따라서 superseded Snapshot replay
  경로가 현재 여러 trigger 간 일치하지 않는다.
  [Run trigger](../alembic/versions/0007_fundamental_metric_registry.py#L606),
  [Run metric trigger](../alembic/versions/0007_fundamental_metric_registry.py#L741),
  [deferred replay manifest](../alembic/versions/0007_fundamental_metric_registry.py#L644)

### 2. 실제 문제가 발생할 수 있는 경로

- 상태 resolver가 client가 제공하는 `recorded_at`과 random UUID tie-break를 사용한다.
  event 기록 순서와 timestamp가 다르거나 동률이면 논리적 마지막 상태가 잘못
  해석될 수 있다.
- 두 server/transaction이 동시에 서로 다른 Snapshot을 Activate하면 Registry별
  lock/unique active invariant가 없어 두 active 상태가 생길 수 있다.
- REVOKE 다음 REACTIVATE가 append되면 현재 active resolver는 다시 active로 본다.
- 신규 Run은 현재 active 상태를 보지만 과거 `data_cutoff_at`과 activation event
  유효시각을 비교하지 않는다.
- 기존 Run이 Snapshot을 참조하는 것과 새 계산/replay는 구분해야 한다. 기존 Run을
  보존하되 REVOKED Snapshot으로 신규 Run 및 replay를 만들면 안 된다.
- Superseded exact replay는 FeatureRun trigger에서 조건부로 통과 가능하나 metric
  manifest row insertion 시 active 검사에서 거부될 수 있다. 이 경로를 해결하지
  않고 “replay supported”라고 간주하면 안 된다.

### 3. 현재 DB 제약조건이 방지하는 부분

- lifecycle event의 event enum, self-reference 불가, actor/reason 필수 및
  evidence digest 형식은 검사한다.
- Snapshot FK는 없는 Snapshot 참조를 막는다.
- lifecycle INSERT 전체가 현재 거부되어 ACTIVE/REVOKE/REACTIVATE 전이는
  **BLOCKED**다.
- **방지하지 않는 부분:** terminal REVOKED 상태, legal state transition, Registry별
  단일 ACTIVE, timestamp ordering, atomic replacement, replay와 lifecycle의 동일
  상태 판정은 보장하지 않는다.

### 4. Repository 또는 Service에서 추가 검증할 부분

- 인증된 lifecycle command를 transaction 안에서 실행한다. Registry row를
  `SELECT ... FOR UPDATE`로 잠그고 현재 상태/대상 Snapshot을 읽은 뒤 전체 전이를
  검증한다.
- 허용 전이는 명시적인 state machine으로 정의한다. `DRAFT→ACTIVE`,
  `ACTIVE→SUPERSEDED`, `ACTIVE→REVOKED`, 승인된 조건의 `SUPERSEDED→REACTIVATE`,
  `SUPERSEDED→REVOKED`만 고려하고, `REVOKED`에서는 어떤 전이도 허용하지 않는다.
- 교체 activation은 이전 Snapshot `SUPERSEDE`와 새 Snapshot `ACTIVATE`를 하나의
  transaction에서 실행한다. 한쪽 event만 commit되는 상태를 허용하지 않는다.
- 입력의 `recorded_at`을 신뢰하지 않는다. DB가 통제하는 monotonically ordered
  per-Snapshot event sequence를 상태 판정의 기준으로 사용한다. `occurred_at`은
  authority 결정 시각, `recorded_at`은 기록 시각으로 역할을 분리한다.
- Run service와 DB trigger 모두 같은 Snapshot state resolver 결과를 사용한다.
  기존 Run은 어떤 lifecycle 전이에도 수정하지 않는다.

### 5. DB Trigger 또는 Constraint로 보호할 부분

- 새 migration에서 Registry별 transaction lock을 lifecycle trigger가 직접 취득해
  서비스 검사를 우회한 INSERT도 직렬화한다.
- per-Snapshot event sequence 또는 동등한 DB 생성 ordering key와
  `UNIQUE(snapshot_id, event_sequence)`를 추가한다. 상태 판정은 client timestamp/
  UUID 정렬이 아닌 이 sequence를 사용한다.
- Trigger에서 현재 상태에 맞지 않는 event를 거부한다. `REVOKE` 이후
  `REACTIVATE`를 항상 거부한다.
- Activation 시 완성된 hash, required membership, effective approval, evidence 및
  policy gates를 검증한다. Registry별 이미 ACTIVE인 Snapshot이 있으면 atomic
  replacement가 아닌 Activate를 거부한다.
- Run trigger는 신규 production Run은 ACTIVE만 허용하고, replay는 원본 Run의
  exact Snapshot/version/input manifest와 일치할 때만 SUPERSEDED Snapshot에 한해
  허용한다. REVOKED는 replay 포함 항상 차단한다.
- `feature_run_registry_metrics`와 metric-input trigger를 Run type에 맞춰 정렬해
  superseded exact replay가 합법적일 때만 통과하도록 한다.

### 6. 필요한 테스트 시나리오

- 각 legal/illegal transition; REVOKED 이후 모든 transition 거부.
- Registry 한 개에서 두 동시 activation을 실행해 한 상태만 활성화되고 replacement
  transaction이 atomic한지.
- 중복/역순 `recorded_at`, 오래된 client timestamp 및 동일 timestamp event에서
  event sequence가 상태를 결정하는지.
- Hash/evidence/approval/membership incomplete Snapshot activation 거부.
- superseded exact replay는 전체 manifest 동일성 검증 후 허용, 단 하나의 input,
  metric version, PIT assessment, code/calendar/cutoff 불일치 또는 REVOKED 상태는
  거부.
- lifecycle 전후 기존 Run/output을 조회해 변경되지 않았음을 확인.

### 7. 기존 데이터와 호환성

- 기존 `feature_runs.registry_snapshot_id`와 `replay_of_run_id` nullable semantics를
  유지한다. Snapshot이 NULL인 기존 Price-only Run은 lifecycle 검사에서 제외한다.
- 기존 Registry Snapshot/event가 있다면 신규 sequence/state resolver로 안전하게
  읽을 수 있는 migration backfill이 필요하다. 실제 rows와 유효 순서는
  **NOT_VERIFIED**.
- 기존 Run/input/output은 삭제하거나 재평가하지 않는다. Lifecycle이 REVOKED가
  되어도 기존 row는 historical reference로 남는다.

### 8. 수정 위험도

**높음.** lifecycle 판정은 동시성, 재현, 신규 계산 허용을 직접 결정한다. 새 DB
resolver와 모든 Run insert path를 같은 규칙으로 변경해야 하며, 기존 replay gate
간 불일치를 해결해야 한다.

### 9. 권장 구현 순서

1. Lifecycle 전이 표, activation 시점, superseded replay, revoke 후 historical
   read/replay 규칙을 확정한다.
2. DB-authoritative event ordering 및 Registry lock 방식 설계.
3. 신규 migration에 state validation, ordering, atomic transition guard 추가.
4. Repository transaction 및 Run/replay trigger를 같은 state machine으로 통합.
5. 상태 전이와 동시성/replay 테스트를 통과시킨다.
6. 이 선행 작업이 끝나기 전 lifecycle INSERT 차단을 제거하지 않는다.

## P0-3. Snapshot PIT Policy pinning

**종합 상태: RISK / BLOCKED.** 테이블에 exact Policy Version 참조와 exact
Assessment ID 참조는 있지만, 둘이 같은 정책인지 강제하지 않으며 현재 assessment
승인 gate도 fail-closed다.

### 1. 현재 구현 위치

- `registry_snapshot_policy_refs`는 `(snapshot_id, metric_key, policy_id)`에
  `policy_version_id`를 고정하고, Policy Version의 실제 `policy_id`와 FK로
  일치시킨다. [모델](../app/db/models.py#L815),
  [migration](../alembic/versions/0007_fundamental_metric_registry.py#L203)
- PIT Assessment는 exact Observation `(id, revision)`, exact
  `policy_version_id`, `assessment_revision`을 저장한다.
  [모델](../app/db/models.py#L914)
- PIT Assessment trigger는 `policy_type='PIT'`, ELIGIBLE의 effective APPROVE,
  evidence link를 검사한다. Approval과 Evidence 삽입은 별도 deny trigger로 현재
  차단된다. **BLOCKED**.
  [PIT validation](../alembic/versions/0007_fundamental_metric_registry.py#L548),
  [deferred evidence](../alembic/versions/0007_fundamental_metric_registry.py#L578)
- Run Metric validator는 정책 ref가 존재하는 경우에만 각 ref의 effective approval을
  확인한다. Required ref 누락을 거부하지 않는다. Historical input trigger는
  Assessment policy의 승인 및 유효기간을 cutoff에서 확인하지만 Snapshot policy
  ref와 같은 ID인지 확인하지 않는다.
  [Run metric policy check](../alembic/versions/0007_fundamental_metric_registry.py#L741),
  [PIT input check](../alembic/versions/0007_fundamental_metric_registry.py#L851)
- `feature_run_metric_observation_inputs.pit_assessment_id`는 exact Assessment를
  저장하며 replay manifest 비교도 assessment ID를 보존한다. 단, 명시적인 Run
  Policy bridge는 없다.
  [모델](../app/db/models.py#L1021),
  [replay check](../alembic/versions/0007_fundamental_metric_registry.py#L644)
- Legacy Observation 입력용 `APPROVED_PIT_POLICY_VERSIONS`는 빈 집합이고
  `save_fundamental_observation()`은 non-NULL `pit_usable_at`을 거부한다.
  [Fundamental Repository](../app/services/fundamental_repository.py#L75),
  [PIT write guard](../app/services/fundamental_repository.py#L445)

### 2. 실제 문제가 발생할 수 있는 경로

- Snapshot에 필요한 PIT policy ref가 없어도 `EXISTS(policy_ref ... NOT EXISTS
  approval)` 검사가 false가 되어 Run Metric이 통과할 수 있다.
- Assessment가 승인된 PIT policy를 참조해도 그 policy가 Snapshot에 고정된
  `policy_version_id`와 다를 수 있다.
- metric definition의 policy requirements는 text field이며 machine-readable
  required policy IDs가 없어 DB가 ref completeness를 계산할 수 없다.
- PIT Assessment trigger는 approval의 기간을 `assessed_at`에 대해 확인하지만
  `policy_versions.effective_from/until`은 이 평가 시점에서 검증하지 않는다.
  Run input 시점 검증은 정책/승인 유효성을 `data_cutoff_at`에 비교한다.
- 미래의 retrospective Assessment를 과거 cutoff Run에서 사용할지 정책이 정해져
  있지 않다. 현재 input trigger는 `pit_usable_at <= cutoff`만 확인하고
  `assessed_at/recorded_at`의 시간 relation은 제한하지 않는다.
- 코드에 public availability source를 받아 `pit_usable_at`을 계산하는 활성
  assessment service는 확인되지 않았다. 기존 SEC filing resolver는
  `pit_usable_at=None`을 만든다. [SEC filing resolver](../app/services/sec_filing_resolver.py#L142)

### 3. 현재 DB 제약조건이 방지하는 부분

- Snapshot Policy Ref의 policy ID/version 불일치, Assessment의 Observation revision
  불일치, PIT이 아닌 Policy Type 참조, invalid status/precision/time fields는
  FK/CHECK/trigger가 방지한다.
- `ELIGIBLE` Assessment에 effective approved Policy 및 verified evidence가 없으면
  거부되도록 되어 있다.
- **방지하지 않는 부분:** Snapshot의 required policy completeness, Assessment와
  Snapshot Policy Ref의 exact equality, 평가 시점에서 Policy Version 자체의
  effective 범위, 미래 평가의 사용, 승인 취소의 chain semantics는 보장하지 않는다.

### 4. Repository 또는 Service에서 추가 검증할 부분

- Metric Definition Version마다 필요한 policy type/IDs를 기계가 읽을 수 있는
  immutable contract로 정의한다. 어느 정책이 mandatory인지 결정 전에는 어떤
  Snapshot도 executable로 만들지 않는다.
- Snapshot draft finalization 시 해당 Metric의 모든 mandatory policy ID가
  정확히 하나의 approved Policy Version에 고정됐는지 검증한다.
- PIT assessment service는 exact Observation revision과 Snapshot membership의
  exact policy version을 입력으로 받는다. 추정 timestamp를 만들거나 SEC
  `filed_at`/`accepted_at`/`available_at`을 public availability와 혼동하지 않는다.
- Run validation에서 `assessment.policy_version_id ==
  snapshot_policy_ref.policy_version_id`를 강제한다. Assessment ID와 정책 ID를
  함께 Run audit manifest에 반환한다.
- Data cutoff applicability와 policy/approval authorization at execution time을
  분리한다. 평가 시점에 허용된 정책, 입력 cutoff에 적용되는 정책, 실제 Run 등록
  시점에 취소되지 않은 권한의 관계를 문서화한다.
- Run replay는 기존 assessment ID와 policy ID를 동일하게 유지하고 새 Assessment를
  “latest”로 다시 조회하지 않는다.

### 5. DB Trigger 또는 Constraint로 보호할 부분

- Definition이 요구하는 정책을 별도 immutable normalized relation으로 표현하는
  신규 schema를 추가하거나, 동일하게 명확한 versioned contract를 DB에서 조회할
  수 있게 한다. 단순 free text는 constraint 용도로 사용하지 않는다.
- Finalize/Activate trigger는 각 required policy ref의 존재/유일성, Policy Type,
  immutable version/hash 및 effective approval/evidence를 검증한다.
- Historical input trigger는 Assessment `policy_version_id`가 같은
  `(snapshot_id, metric_key, policy_id)` policy ref에 연결되는지 검사한다.
- Assessment insert trigger는 Policy와 Approval의 validity를 `assessed_at`에
  함께 확인하고, 정책 허용에 따라 assessment 시점의 effective range를 적용한다.
- Run input trigger는 Assessment의 `pit_usable_at`/precision, exact revision,
  Policy pin, cutoff validity를 한 곳에서 검증한다. Existing legacy
  `registry_snapshot_id IS NULL` 경로는 별도 분기 그대로 유지한다.
- Assessment는 UPDATE/DELETE 불가 상태를 유지하고 re-assessment는 새 revision/
  ID를 append한다.

### 6. 필요한 테스트 시나리오

- Snapshot policy ref 누락, 중복 logical policy, wrong `policy_id`/version/type을
  finalization 및 Run에서 거부.
- Snapshot이 P05 v1을 pin했는데 Assessment가 P05 v2 또는 다른 PIT policy를
  가리키는 경우 거부.
- Approval/policy effective interval 시작 직전/정각/종료 정각, revoke 시점,
  `assessed_at`, `recorded_at`, `pit_usable_at`, `data_cutoff_at` 경계 조합.
- Assessment 평가가 cutoff 뒤인 케이스의 명시된 정책을 테스트.
- missing/non-eligible Assessment, wrong Observation revision, DATE precision의
  intraday cutoff, future `pit_usable_at`, wrong Asset mapping을 각각 거부.
- exact replay에서 Assessment ID 및 Policy Version이 동일하고, 후속 reassessment가
  이전 Run에 영향을 주지 않는지.
- unapproved policy의 PIT Assessment 및 public-availability 근거가 없는
  `pit_usable_at` 계산이 거부되는지.

### 7. 기존 데이터와 호환성

- 기존 Observation의 `pit_usable_at`/`pit_policy_version` 값을 backfill하거나
  변경하지 않는다. `registry_snapshot_id IS NULL` legacy validation은 유지한다.
- 기존 Price-only Run은 정책 ref/Assessment 검증을 요구하지 않는다.
- 기존 Registry-aware Run이 있다면 Assessment ID와 당시 snapshot policy refs를
  비교해야 하지만 실제 데이터 존재 여부는 **NOT_VERIFIED**다. 불일치가 있으면
  자동 재해석하지 말고 해당 Run을 legacy/audit 상태로 보존한다.

### 8. 수정 위험도

**높음.** PIT 데이터의 point-in-time 정당성과 재현성에 직접 영향을 준다. 정책
requirements를 machine-readable로 확정하고 정확한 공개 시각 근거를 마련하기 전에는
Assessment/Run gate를 열지 않는다.

### 9. 권장 구현 순서

1. Pxx Policy Version requirements, evidence, assessment-time semantics 및 실행
   authorization time을 승인된 정책으로 정의한다.
2. Versioned requirement relation과 Snapshot completeness contract를 추가한다.
3. Assessment service와 approval/policy resolver를 구현하되 `pit_usable_at`은
   검증 근거가 있을 때만 설정한다.
4. 새 migration에서 Policy pin/effective-time trigger를 추가한다.
5. 테스트/외부 감사 근거를 완료하고 나서만 PIT assessment/Run gate를 검토한다.

## P0-4. Taxonomy Mapping과 Observation 호환성

**종합 상태: RISK / PARTIALLY_VERIFIED.** Entity-Asset와 Revision/Cutoff의 일부
검증은 있지만 Observation의 실제 회계/Taxonomy 의미와 선택된 Registry Mapping 간
연결은 보장되지 않는다.

### 1. 현재 구현 위치

- `taxonomy_mapping_versions`는 exact Definition Version, version label, scope,
  status 및 optional hash를 저장한다. `taxonomy_mapping_concepts`는 namespace,
  release, QName, applicability key/scope, unit/period/context constraints를
  저장한다. applicability constraint 필드 중 일부는 자유 텍스트다.
  [모델](../app/db/models.py#L669),
  [concept model](../app/db/models.py#L690),
  [migration](../alembic/versions/0007_fundamental_metric_registry.py#L123)
- Membership은 Mapping Version과 Definition Version을 복합 FK로 고정하고 Run
  Metric은 membership의 exact mapping ID와 같은지 검사한다.
- Run metric trigger는 Mapping Version Approval row의 존재를 확인하지만
  `taxonomy_mapping_versions.mapping_status` 또는 선택된 mapping concept의
  disposition을 실행 시 재검증하지 않는다. Mapping Version 상태 enum에는
  `REJECTED`와 `DEPRECATED`도 포함된다.
- Registry Run input trigger는 Observation revision, Asset/entity mapping, cutoff
  및 PIT Assessment 일부를 검사한다. Observation의 `taxonomy`, `xbrl_concept`,
  `context_id`, `unit`, `currency`, period, form/accession/vintage가 실제 Mapping
  Concept/Definition 조건을 만족하는지는 검사하지 않는다.
  [Registry input trigger](../alembic/versions/0007_fundamental_metric_registry.py#L851)
- Legacy observation trigger는 entity/asset/cutoff/revision을 검증한다.
  [0004 input trigger](../alembic/versions/0004_fundamental_data.py#L286)
- Fundamental entity-to-Asset mapping은 valid interval, source, quality를 저장한다.
  DB trigger는 overlapping/conflicting mapping을 막고 UPDATE는 `valid_to`를 한 번
  닫는 경우만 허용한다. Repository는 양쪽 entity/asset 존재, time, source, quality를
  검증한다. [0004 trigger](../alembic/versions/0004_fundamental_data.py#L175),
  [Repository](../app/services/fundamental_repository.py#L225)

### 2. 실제 문제가 발생할 수 있는 경로

- Mapping Version FK가 맞더라도 Run input Observation의 QName/taxonomy가 해당
  `taxonomy_mapping_concepts`의 namespace/release/qname과 다를 수 있다.
- Applicability scope, allowed units, period, context dimension 조건은 textual
  description이면 DB가 의미를 비교할 수 없다. Raw `context_id`는 filing context의
  의미 차원/segment를 정규화한 값으로 보장되지 않는다.
- Observation `metric`/`normalization_version` 필드는 immutable legacy
  interpretation이고 Registry Mapping의 승인 대용이 아니다. 값을 overwrite해
  Mapping을 반영하면 기존 source provenance와 재현성을 깨뜨린다.
- Mapping V1에서 V2로 변경하면 새 Run이 V2를 잘못 사용하지 않도록 Snapshot
  membership이 exact V1/V2 ID를 고정해야 한다. 현재 FK는 이를 지원하지만
  Observation-to-concept matching을 연결하지 않는다.
- issuer Observation에 `asset_id=NULL`이면 cutoff 시점의 entity-Asset mapping을
  검사한다. 다만 어떤 mapping row를 Run이 사용했는지 manifest가 pin하지 않는다.
  `valid_to`를 과거 시점으로 닫으면 기존 Run이 참조한 매핑을 사후 변경할 수 있다.
- Observation에 직접 `asset_id`가 있는 경우 entity-Asset mapping 조회는 생략된다.
  이 직접 연결의 출처/유효성이 SEC entity와 asset 사이에서 검증되었는지 별도
  보장은 필요하다.

### 3. 현재 DB 제약조건이 방지하는 부분

- Taxonomy Mapping Version은 exact Definition Version에 귀속되고 Membership은
  exact Definition/Mapping/Normalization version을 참조한다.
- Taxonomy concept의 namespace/release/qname/applicability key는 필수이고 같은
  mapping version에서 duplicate applicability tuple을 막는다. `APPROVED` concept
  insert는 exact Mapping Version Approval이 있어야 하지만 Approval inserts 자체가
  현재 막혀 있다.
- **방지하지 않는 부분:** Run의 Mapping Version Approval 존재 검사만으로는
  Mapping Version의 `REJECTED`/`DEPRECATED` 상태나 해당 concept disposition을
  실행 시점에 차단하지 않는다. Approval write path가 열릴 경우 state와 approval을
  결합하는 Run gate가 필요하다.
- Observation row에는 one-value, period shape, currency length, revision lineage,
  source payload hash 및 provider/source consistency checks가 있다.
- Entity-Asset FK, valid interval, overlapping mapping 방지, cutoff에 해당하는
  mapping 존재 확인이 있다.
- **방지하지 않는 부분:** 경제적 의미의 equivalence, unit/currency scale,
  dimension/context equivalence, filing-vintage policy 부합, exact entity-asset
  mapping row를 Run에 pin하는 것은 보장하지 않는다.

### 4. Repository 또는 Service에서 추가 검증할 부분

- Mapping compiler/validator가 Registry Definition의 의미 규칙과 Mapping
  Concepts를 검사한다. Mapping review는 공식 taxonomy release, QName, unit,
  period, context/dimension, filing vintage 및 evidence를 함께 검토한다.
- Observation selector는 exact Snapshot/Definition/Mapping/Normalization ID에
  해당하는 후보만 선택하고 ambiguity가 있거나 조건을 parse/verify할 수 없으면
  reject/no-value로 처리한다.
- Raw context string을 의미 signature로 오인하지 않는다. SEC context와 dimensions를
  deterministic하게 파싱/정규화하는 collector/parser artifact version을 pin한다.
- Entity-to-Asset link는 verified evidence와 cutoff validity를 검사하고, Run
  입력/manifest에 사용한 exact mapping identity(예: `(fundamental_entity_id,
  asset_id, valid_from)` 또는 immutable mapping event ID)를 기록한다.
- Mapping 변경은 기존 version UPDATE가 아니라 새 immutable Mapping Version 및 새
  Snapshot으로 발행한다. 기존 Run의 mapping identity/output은 변경하지 않는다.
- 회계 의미, segment/consolidated 판단, sign convention, ratio/derived semantics는
  구조적 DB check로 증명할 수 없다. 독립적 human review와 authoritative evidence가
  필요하다.

### 5. DB Trigger 또는 Constraint로 보호할 부분

- Mapping applicability를 가능한 범위에서 normalized relational fields로
  구조화한다. Run input trigger에서 Observation taxonomy namespace, taxonomy
  release, QName이 exact selected Mapping Concept와 일치하는지 검사한다.
- Machine-readable unit family, allowed unit, period type 및 normalized context
  signature를 parser가 제공하는 경우 해당 값과 Definition/Concept constraints를
  비교한다. Parser uncertainty/missing metadata는 fail closed로 처리한다.
- Membership Definition/Mapping relation과 Run metric ID의 exact match는 기존 FK
  및 trigger로 유지한다.
- Run Metric 검증은 Mapping Version의 허용 상태와 실제 선택된 Concept disposition이
  executable인지 확인한다. 상태 전이/승인 효력은 exact mapping approval resolver와
  일치시킨다.
- 새 migration에서 Run metric input과 selected Mapping Concept identity를 잇는
  audit link 또는 immutable validation result를 추가할지 검토한다. 여러 Concept
  중 실제 선택 Concept를 고정하려면 run input row에 concept ID를 기록해야 한다.
- Entity-Asset mapping을 immutable event/version으로 만들고, Run input에서 exact
  mapping identity를 FK로 참조한다. 기존 `valid_to` closure를 유지해야 한다면
  close 시점을 `recorded_at`보다 과거로 backdate하지 못하게 하고, 과거 Run의
  mapping resolution을 덮어쓰지 못하게 한다.
- DB는 literal identity, interval 및 version references를 검증하고 accounting
  equivalence나 evidence의 진실성을 판정하지 않는다.

### 6. 필요한 테스트 시나리오

- 올바른/wrong taxonomy namespace, release, QName, mapping version 및 exact
  definition mismatch를 DB에서 거부.
- allowed unit, currency, period type, missing context, consolidated/segment
  dimension 및 parser ambiguity의 positive/negative cases.
- Raw `context_id`가 달라도 의미 signature가 동일/다른 경우 정확히 구분되는지.
- old Mapping V1 Run 및 output은 보존하고, 새 Snapshot이 V2만 고정하는지; Run에서
  V1/V2 혼합을 거부하는지.
- entity/asset mapping cutoff 경계, overlapping mapping, direct `asset_id` path,
  mapping closure 이후의 historical Run 조회/재현성.
- 의미상 잘못되었으나 구조상 valid한 concept mapping은 DB가 승인하지 않고
  authority/evidence review 없이 `APPROVED`가 되지 않는지.

### 7. 기존 데이터와 호환성

- 기존 Observation의 `metric`, `normalization_version`, taxonomy, context, source
  payload 및 revision을 수정하지 않는다.
- 기존 legacy Run input 검증과 `registry_snapshot_id=NULL` 경로는 유지한다.
- 기존 `fundamental_entity_assets`의 composite identity를 새 event/version link로
  참조할 migration backfill이 필요하면 원본 row를 그대로 두고 derived reference만
  만든다. 실제 Run이 mapping을 어떻게 해석했는지는 **NOT_VERIFIED**.
- 신규 Mapping 적용은 새 Snapshot/Run에만 적용하고 이미 저장된 output을 재계산/
  재해석하지 않는다.

### 8. 수정 위험도

**높음.** 자동 정규화는 회계 의미를 잘못 확정할 수 있다. 구조적 검증과
human/evidence 검증의 경계를 먼저 합의하고, 불확실한 Observation을 자동으로
실행 가능한 metric으로 승격하지 않는다.

### 9. 권장 구현 순서

1. Mapping review contract와 accounting-vintage/context semantics를 확정하고
   authoritative evidence를 식별한다.
2. Parser output의 taxonomy/unit/period/context signature와 버전을 설계한다.
3. Entity-Asset exact mapping identity 및 bitemporal/append-only 변경 기록을 설계한다.
4. 새 migration에서 normalized mapping criteria, exact Run input references 및
   DB-level structural guard를 추가한다.
5. Service selection/validation과 DB trigger를 같은 versioned contract로 연결한다.
6. ambiguity, legacy compatibility, historical Run 및 Mapping V1→V2 회귀 테스트를
   통과시킨다.
7. 별도 승인/evidence 없이는 Mapping을 실행 가능하게 만들지 않는다.

## P1-1. DRAFT Snapshot Membership 편집 통제

**종합 상태: RISK / BLOCKED.** 0007은 모든 Registry 테이블을 UPDATE/DELETE
불가하게 만들지만 implementation freeze는 DRAFT membership 편집을 허용한다.
Hash write 역시 현재 차단되어 있으므로 편집 가능한 draft에서 sealed Snapshot으로
넘어가는 프로토콜이 없다.

### 1. 현재 구현 위치

- `registry_snapshot_memberships`의 PK는 `(snapshot_id, metric_key)`이고 exact
  Definition/Mapping/Normalization version을 참조한다. `review_state`는
  `DRAFT`, `REVIEW_REQUIRED`, `CONDITIONAL`, `APPROVED`, `REJECTED`,
  `DEPRECATED`를 허용한다.
  [모델](../app/db/models.py#L786),
  [migration](../alembic/versions/0007_fundamental_metric_registry.py#L179)
- `reject_registry_mutation()` trigger가 19개 Registry table 모두에서
  `BEFORE UPDATE OR DELETE`를 거부한다. 따라서 DRAFT도 수정/삭제가 불가하다.
  [immutable triggers](../alembic/versions/0007_fundamental_metric_registry.py#L423)
- Snapshot hash는 현재 non-NULL insert가 거부되고 Snapshot row는 immutable이다.
  `create_draft_snapshot()`만 구현되어 있으며 membership writer/finalizer는
  확인되지 않는다. [hash deny](../alembic/versions/0007_fundamental_metric_registry.py#L468),
  [Repository](../app/services/fundamental_metric_registry_repository.py#L19)

### 2. 실제 문제가 발생할 수 있는 경로

- Draft membership에 잘못된 Metric/버전을 한 번 넣으면 row를 수정/삭제할 수
  없고 PK 때문에 같은 Snapshot/Metric의 대체 row도 넣을 수 없다.
- 전역 append-only를 일부만 완화하면 hash 계산/승인과 동시 편집이 경합해
  승인한 manifest와 실제 published content가 달라질 수 있다.
- Hash를 먼저 계산하고 commit한 뒤 concurrent writer가 child row를 변경하면
  hash가 실제 member set을 대표하지 않는다. 현재 child rows immutable이지만
  draft editing을 열 때 이 속성이 바뀐다.
- 승인/증거가 이미 달린 membership을 편집하면 approval/evidence가 승인한 내용을
  변경할 수 있다.

### 3. 현재 DB 제약조건이 방지하는 부분

- 현재 trigger는 모든 UPDATE/DELETE를 막으므로 DRAFT/ACTIVE/REVOKED 모두
  변경 불가능하다. 이것은 안전하지만 설계가 요구한 Draft 편집 기능도 차단한다.
- PK/FK/Check는 membership의 key, references, review state, interval을 검사한다.
- **방지하지 않는 부분:** INSERT는 append-only trigger에 포함되지 않는다.
  DRAFT parent인지, Snapshot hash 유무, approval/lifecycle 시작 여부에 따라
  Membership/Policy Ref/Dependency 추가를 제한하는 guard는 별도 검토가 필요하다.
- Snapshot header의 hash는 현재 non-NULL 불가이고, mutable DRAFT window/finalize
  ordering을 구현하지 않는다.

### 4. Repository 또는 Service에서 추가 검증할 부분

- Draft edit API는 parent Snapshot을 lock하고 exact current state를 재검증한다.
- 권장 lifecycle: `DRAFT/UNHASHED`에서만 membership/policy/dependency 수정 →
  review submission 시 parent를 lock하고 manifest를 freeze →
  승인/evidence 대상 digest에 고정 →
  마지막으로 canonical hash를 기록하고 write-once seal →
  이후 모든 child mutation 거부.
- 구현 동결 문서의 hash manifest가 approvals/evidence digest까지 포함하는 경우
  순환 의존을 피하도록 승인 대상 digest와 final Snapshot hash의 입력 계약을
  명시한다. 승인은 immutable sealed content digest를 대상으로 하고, 최종 Snapshot
  hash에는 exact approval/evidence decision digests를 포함하는 방식을 우선 검토한다.
- hash 오류/authority 실패 시 partial seal 또는 부분 승인 상태가 남지 않도록 한
  transaction에서 상태 전환한다.
- UI/Repository에서 DRAFT 변경과 published Snapshot 변경을 명확히 분리한다.

### 5. DB Trigger 또는 Constraint로 보호할 부분

- Membership, Policy Ref, Dependency의 INSERT/UPDATE/DELETE trigger는 parent
  `registry_snapshots` row를 `FOR UPDATE`로 잠그고 다음 조건에서만 허용한다.
  - parent가 아직 unpublished DRAFT;
  - `snapshot_hash IS NULL`;
  - 해당 Snapshot에 activation/lifecycle event가 없음;
  - approvals가 이미 연결되어 있지 않음(또는 승인 대상 digest가 바뀌지 않음).
- Finalize trigger/function도 같은 parent lock을 먼저 취득해 edit과 serialize한다.
  모든 manifest child set을 검증한 뒤 hash를 정확히 한 번 기록하며 hash가 기록된
  뒤에는 child/header 변경을 거부한다.
- `snapshot_hash`를 NULL에서 non-NULL로 바꾸는 write-once 조건은 검증된 JCS
  implementation과 manifest completeness가 준비된 뒤에만 허용한다. 동일 값
  overwrite도 금지한다.
- ACTIVE, SUPERSEDED, REVOKED Snapshot은 항상 child INSERT/UPDATE/DELETE를 거부한다.
  REVOKED terminality는 별도 lifecycle guard도 함께 강제한다.
- Parent lock만으로 전체 구현의 deadlock이 사라진다고 가정하지 않는다. 다수 child
  변경 순서와 parent-first lock order를 Repository 및 trigger 모두에서 일관되게
  적용한다.

### 6. 필요한 테스트 시나리오

- DRAFT/unhashed membership insert/update/delete가 허용되고 FK/interval-invalid
  update는 실패하는지.
- ACTIVE/REVOKED, hashed, approval-submitted/sealed Snapshot에서 child mutation은
  모두 거부되는지.
- concurrent draft edit와 finalize가 직렬화되어 hash와 final membership set이
  일치하는지.
- 같은 Snapshot/Metric의 잘못된 membership을 안전하게 교체하고, duplicate PK 및
  stale editor version이 거부되는지.
- approval/evidence 대상 digest가 달라지는 수정은 거부되고, 수정이 필요하면 새
  Draft Snapshot을 만들도록 하는지.
- finalize transaction 실패 시 hash/seal/approval projection이 부분 commit되지 않는지.

### 7. 기존 데이터와 호환성

- 현재 상태에서 Snapshot hash/activation/approval은 blocked이고 실제 Draft
  membership row가 있는지는 **NOT_VERIFIED**다.
- 신규 migration은 기존 Registry rows를 UPDATE/DELETE하지 않는다. 기존
  unhashed Draft를 발견하면 안전상 immutable로 취급하고 새 Draft를 만드는 것을
  기본 backfill 정책으로 삼는다.
- Published/Run-referenced Snapshot은 변경하지 않는다. Price-only 및 기존
  Snapshot NULL Feature Run은 영향이 없어야 한다.
- 구현 freeze의 “DRAFT membership may be edited” 규칙과 기존 모든-table
  append-only trigger 사이의 차이는 신규 정책으로 명확히 해소해야 한다.

### 8. 수정 위험도

**중간~높음.** DRAFT만 열 수 있으나 finalize/hash/approval race는 release 무결성에
영향을 준다. Hash와 approval serialization이 완성되지 않은 상태에서 UPDATE/DELETE
trigger를 단순 제거하는 방식은 금지한다.

### 9. 권장 구현 순서

1. Draft가 mutable인 마지막 시점, review submission/seal 시점, approval/hash 순서를
   정한다.
2. Hash manifest 및 approval target digest 계약을 순환 없이 확정한다.
3. 새 migration에서 parent-lock 기반 draft mutation/finalize/write-once guards를
   추가한다.
4. Repository draft editing API와 transaction ordering을 구현한다.
5. 동시 편집, finalization, failure rollback 및 immutable release 테스트를 완료한다.
6. hash/authority가 준비되기 전에는 현재 global fail-closed guards를 유지한다.

## P1-2. TRUNCATE 및 권한 방어

**종합 상태: RISK / PARTIALLY_VERIFIED.** 19개 Registry table의 UPDATE/DELETE는
row trigger 대상으로 선언되었지만 TRUNCATE는 대상이 아니다. 실제 role privilege는
확인하지 않았다.

### 1. 현재 구현 위치

- 0007 `_REGISTRY_TABLES`에는 19개 Registry table이 있고 공통 trigger는
  `BEFORE UPDATE OR DELETE ... FOR EACH ROW`다.
  [목록/trigger](../alembic/versions/0007_fundamental_metric_registry.py#L16),
  [생성부](../alembic/versions/0007_fundamental_metric_registry.py#L423)
- PostgreSQL의 TRUNCATE는 row-level DELETE event가 아니므로 이 trigger로
  차단되지 않는다.
- Repository는 ORM Session 기반 일반 작업만 가지고 있고 TRUNCATE 권한/DB role
  분리를 설정하는 코드 경로는 확인되지 않았다.
- **NOT_VERIFIED:** 실제 DB의 grants, owner, migration role/runtime role 및
  superuser 여부.

### 2. 실제 문제가 발생할 수 있는 경로

- table owner 또는 TRUNCATE 권한이 있는 runtime/migration-adjacent role이
  `TRUNCATE ... CASCADE`를 실행하면 append-only history가 row trigger를 거치지 않고
  비워질 수 있다.
- application layer에서 삭제 API를 제거해도 direct SQL, 운영 도구, compromised
  application credential에는 방어가 되지 않는다.
- 권한만 제한해도 table owner/superuser는 trigger disable/drop 또는 DDL로 우회할 수
  있다. 따라서 privilege separation과 DB trigger는 서로 다른 threat boundary다.

### 3. 현재 DB 제약조건이 방지하는 부분

- row UPDATE/DELETE는 Registry append-only trigger로 차단되도록 선언됐다.
- FK `ON DELETE RESTRICT`는 참조 행의 삭제를 추가로 막을 수 있으나, 전체 대상
  truncate 및 cascade/비참조 history 제거의 전역 방어가 아니다.
- **방지하지 않는 부분:** TRUNCATE, DDL, trigger disable, table owner/superuser
  작업은 현재 row trigger로 보장되지 않는다.

### 4. Repository 또는 Service에서 추가 검증할 부분

- runtime DB credential에는 필요한 최소 DML 권한만 부여하고 Registry history table에
  TRUNCATE, DELETE, UPDATE, ALTER, DROP, TRIGGER 권한을 부여하지 않는다.
- migration/owner credential은 별도 secret/role로 관리하며 normal application
  process에 전달하지 않는다. Migration 수행 뒤에는 runtime role만 사용한다.
- 권한 drift를 deployment/preflight audit에서 확인하되 pass-shaped default를
  두지 않는다. 권한 점검 실패 시 application을 fail closed로 시작한다.
- superuser/owner는 일반 application threat model 밖의 trusted DBA 역할임을
  명시하고, 승인된 운영 변경은 별도 audited procedure로 수행한다.

### 5. DB Trigger 또는 Constraint로 보호할 부분

- 새 migration에서 19개 각 테이블에 statement-level
  `BEFORE TRUNCATE FOR EACH STATEMENT` trigger를 설치해 명시적으로 예외를
  발생시킨다. PostgreSQL의 TRUNCATE trigger가 table truncate 경로에서 실행되는
  버전/조건은 PostgreSQL 16 isolated integration test로 검증한다.
- `TRUNCATE ... CASCADE`를 포함해 관련 Registry table마다 guard가 실행되는지
  확인한다. Trigger가 disable된 상태나 DDL drop은 privilege control로 막는다.
- Runtime role에 대해 Registry table `TRUNCATE/DELETE/UPDATE` 및 DDL privilege를
  revoke하고 least-privilege grants만 부여한다. 실제 Role 명칭은 환경 구성 전에
  확정하지 않는다.
- migration owner와 runtime role을 분리한다. Superuser가 trigger를 우회할 수
  있으므로 trigger를 유일한 보호로 설명하지 않는다.

### 6. 필요한 테스트 시나리오

- 19개 각 table의 `TRUNCATE`를 runtime role로 실행해 statement trigger가 거부하는지.
- 여러 table 및 `TRUNCATE ... CASCADE`에서 모든 관련 guard가 실행되는지.
- Runtime role이 권한상 `TRUNCATE`, `DELETE`, Registry DDL 및 trigger disable을 할
  수 없는지 catalog/privilege introspection.
- Migration owner만 DDL을 수행할 수 있고 runtime application credential은 그
  privilege를 갖지 않는지.
- 기존 UPDATE/DELETE append-only 테스트와 새 TRUNCATE 테스트를 독립적으로 확인.
- Superuser/table owner는 trigger/권한 정책을 바꿀 수 있다는 운영상 한계를 문서화.

### 7. 기존 데이터와 호환성

- 제안된 guard 및 grants는 기존 row를 변경하지 않고 삭제만 추가로 제한한다.
- Migration 적용 시 현재 Registry table contents를 유지한다. `TRUNCATE`나 table
  rebuild는 사용하지 않는다.
- 기존 test fixture가 동일 credential로 migration과 테스트를 수행한다면 role
  separation 테스트 환경을 별도로 마련해야 한다. fixture의 실제 privilege/
  production role 관계는 이 조사에서 **NOT_VERIFIED**.

### 8. 수정 위험도

**중간.** Trigger는 좁은 변경이지만 권한 분리는 deployment와 fixture 운영에
영향을 준다. PostgreSQL 16 동작과 사용 중인 role grants를 검증하지 않고 운영
credential을 즉시 변경하면 배포/복구 경로가 중단될 수 있다.

### 9. 권장 구현 순서

1. migration owner와 runtime role의 소유권/privilege matrix를 정의한다.
2. isolated PostgreSQL 16에서 TRUNCATE statement trigger 동작을 확인하는 migration
   및 DB test를 설계한다.
3. 새 migration에 19개 TRUNCATE guard를 추가한다.
4. 별도 infra migration/deployment 절차에서 runtime grants를 최소화한다.
5. 실제 migration/runtime role로 권한 introspection과 negative tests를 수행한다.
6. 모든 table/role 검증 전 append-only 보장이 완성됐다고 선언하지 않는다.

## DB와 Application 책임 경계

| 검증 책임 | 권장 단일 책임 |
|---|---|
| Authenticated actor, role, target authorization, separation of duties | Repository/Service의 trusted ApprovalAuthority; DB에는 검증된 decision reference만 전달 |
| Approval chain target, revoke state, effective interval, race serialization | DB trigger/function + transaction lock; Service는 같은 resolver를 호출하고 결과를 명시적으로 반환 |
| Snapshot legal transition, Registry별 단일 ACTIVE, terminal REVOKED | DB transaction-level state guard; Repository가 승인된 command 및 evidence를 검증 |
| Snapshot manifest canonicalization과 deterministic hash | 검증된 JCS implementation 및 Service; DB는 write-once/hash format/immutability를 강제 |
| required policy refs 및 Assessment exact policy pin | Machine-readable immutable definition requirement + DB FK/trigger; Service는 정책/evidence completeness를 사전 검증 |
| Taxonomy literal/version/period structural match | DB와 normalized parser output; Service는 후보 선택/ambiguity reject |
| 회계 의미, 경제적 equivalence, evidence 신뢰성 | 독립된 human reviewer/authoritative evidence. DB 제약으로 진실성을 주장하지 않음 |
| Draft locking/finalize order | Repository transaction orchestration + DB parent-lock trigger |
| UPDATE/DELETE/TRUNCATE | DB triggers 및 runtime role grants 둘 다; DB owner/superuser는 별도 trusted boundary |
| 기존 Run/Observation immutability와 replay manifest | DB FK/append-only/deferred consistency triggers + Service의 deterministic replay contract |

Application 검증만 두어도 direct SQL writer가 우회할 수 있고, DB trigger만 두어도
trusted identity, 회계 의미, 외부 evidence를 인증할 수 없다. 각 invariant은 하나의
정식 DB-enforced predicate를 기준으로 하고 Service는 그 규칙의 사용자 친화적
preflight 및 오류 분류를 담당한다.

## 신규 Migration 및 테스트 묶음 설계

0007은 forward-only이며 변경하지 않는다. 해결된 작업은 독립적인 새 revision(예:
다음 migration revision)에 나누어 넣고, 운영 DB 접속 전에 승인된 격리 PostgreSQL
16에서 검증한다.

### Migration 논리 묶음

1. **Approval/lifecycle state foundation:** target decision ordering, exact supersedes
   validation, trusted DB sequence, Registry lock 및 transition trigger.
2. **PIT and mapping exactness:** machine-readable policy requirements, policy-ref
   completeness, Assessment-to-Snapshot policy match, mapping concept/run input identity
   및 issuer-Asset mapping reference.
3. **Draft finalize protocol:** conditional draft membership mutation, parent lock,
   hash write-once/freeze, approval/evidence digest order. Hash/authority 구현이 준비된
   경우에만 hash/approval deny trigger를 대체한다.
4. **Append-only hardening:** 모든 Registry table의 statement-level TRUNCATE
   rejection trigger. Runtime grants는 DB schema migration과 구분된 deployment
   privilege change로 관리한다.
5. 각 migration은 append-only history를 보존하며 destructive table recreation,
   기존 Observation/Run UPDATE 및 `pit_usable_at` backfill을 금지한다.

### Migration/DB 테스트 순서

1. 새 isolated PostgreSQL 16 DB에서 baseline부터 현 head 및 각 새 migration까지
   적용한다. 운영 DB와 기존 test DB는 사용하지 않는다.
2. PostgreSQL catalog로 19개 trigger, 새 constraints/indexes, function definitions,
   privileges, revision chain을 확인한다.
3. 먼저 negative-path constraints/trigger, 이후 authorized positive-path,
   temporal boundary, concurrency test를 실행한다.
4. Stage 1/2 기존 Price Feature, Fundamental Observation/Entity-Asset, SEC
   Collection/Payload Store 테스트를 regression 실행한다.
5. 테스트 fixture의 transaction rollback과 append-only row-count guard가 신규
   event/lock/grants 모델에서도 유지되는지 확인한다.
6. 실제 운영 데이터/권한 검증은 별도 승인된 read-only procedure로 분리한다. 이
   설계 문서 작성 단계에서 어떠한 테스트나 DB 검증도 수행하지 않았다.

## 전체 권장 구현 순서와 선행 조건

| 순서 | 항목 | 선행 조건 | 완료 gate |
|---|---|---|---|
| 1 | P0-1 Approval revoke semantics | Identity provider, 승인 주체, 소급 취소 및 replay 정책 | 결정 chain/as-of semantics와 동시성 테스트 |
| 2 | P0-2 Snapshot lifecycle | Lifecycle authority, state transition/replay 정책 | terminal revocation, atomic replacement, concurrent single-active 검증 |
| 3 | P0-3 PIT policy pinning | Machine-readable policy requirements, authoritative availability evidence | exact policy pin, assessment timing/cutoff 및 no-policy deny 테스트 |
| 4 | P0-4 Mapping/Observation compatibility | taxonomy parser/version, human accounting review, entity mapping provenance | exact concept/unit/context/vintage 및 immutable mapping pin 테스트 |
| 5 | P1-1 Draft edit/seal | Hash profile/JCS implementation, approval digest contract, P0 decision model | concurrent draft edit/finalize와 hash immutability 검증 |
| 6 | P1-2 TRUNCATE/privileges | migration owner/runtime role matrix | 19 tables/role privilege integration tests |
| 7 | Gate enablement decision | P0/P1 DB + service + regression suites 모두 통과 및 독립 검토 | deny triggers를 제거/대체할 별도 명시 승인 |

P0-1~P0-4가 완료되기 전 Metric 승인/활성화 또는 PIT `pit_usable_at` 생성을
허용하지 않는다. P1-1은 hash/approval gate 의존성이 충족될 때만 구현한다.
TRUNCATE 방어는 다른 의미 검증과 독립적으로 설계할 수 있지만 role matrix와
격리 PostgreSQL 검증을 선행한다.

## 완료 및 미검증 항목

- 6개 위험의 현재 코드 경로와 제안된 Service/DB 책임을 기록했다.
- 기존 Run 및 Observation은 불변 historical evidence로 보존하고, 새 실행/replay는
  승인/취소 시점 및 Snapshot state에 따라 별도로 통제하도록 설계했다.
- 신규 migration과 DB test가 필요한 내용을 계획했으나 migration/test 구현은 하지
  않았다.
- PostgreSQL catalog, 실제 데이터, DB role grants, trigger 실행 결과는
  **NOT_VERIFIED**다.
- SEC/network, database, migrations, pytest를 사용하지 않았고, metric approval,
  activation, snapshot hash, PIT timestamp도 생성하지 않았다.
