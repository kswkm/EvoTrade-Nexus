# Stage 2-3C-5C — Fundamental Metric Registry v1 Integrity Audit

## 감사 범위와 증거 한계

이 문서는 소스 코드, ORM 메타데이터 선언, Alembic migration, 기존 테스트와
구현 동결 문서를 읽어 수행한 정적 감사다. DB 환경변수는 사용하지 않았고,
PostgreSQL 연결, SQL 실행, migration, pytest, 네트워크 요청은 수행하지 않았다.

상태 표기의 의미:

- **VERIFIED**: 확인한 코드/문서 안에서 해당 사실을 확인했다. 운영 DB에 대한
  실측을 의미하지 않는다.
- **PARTIALLY_VERIFIED**: 소스 선언 또는 일부 테스트는 확인했으나 실제 DB 또는
  전체 경로에서 검증하지 않았다.
- **NOT_VERIFIED**: 이번 읽기 전용 감사만으로 사실을 확정할 수 없다.
- **RISK**: 명시된 코드 경로에 무결성 공백 또는 향후 활성화 시 위험이 있다.
- **BLOCKED**: 현재 코드가 의도적으로 작업을 거부한다.

사용자가 전달한 Stage 2-3C-5B의 “전체 테스트 159개 통과”는 기존 결과로
기록하되, 이번 감사에서 재실행하거나 독립적으로 확인하지 않았다. PostgreSQL
실제 catalog와 row 상태도 확인하지 않았다.

## 요약

1. 0007 migration은 `0006_collect_store`를 부모로 두며 19개 Registry 테이블을
   정의한다. 대응 ORM 모델과 migration의 정적 선언을 검토한 결과, 발견한
   구조적 불일치는 없었다. 실제 PostgreSQL catalog에서의 일치 여부는
   **NOT_VERIFIED**다.
2. `feature_runs.registry_snapshot_id` 및 `replay_of_run_id`는 nullable로 추가되어
   Price-only/기존 Run 호환성을 보존하는 설계다. 0007은 기존 Observation 값을
   backfill하거나 `pit_usable_at`을 변경하지 않는다. 실제 DB의 기존 행 상태는
   **NOT_VERIFIED**다.
3. 현재 승인, Snapshot lifecycle, Snapshot hash 및 검증된 Evidence 승격은 모두
   fail-closed다. 따라서 승인/활성 Snapshot을 사용하는 정상 Registry Run은 현재
   불가능하다. 이것은 안전 차단이며, 완료된 승인/활성화 기능으로 간주하면 안 된다.
4. 다음 위험은 이 차단이 해제되기 전 해결해야 한다.
   - Snapshot membership까지 일괄 append-only라 문서가 허용한 DRAFT 편집이 불가함.
   - 승인 취소 이벤트가 기존 APPROVE를 무효화하지 않는 조회 구조.
   - Snapshot에 Policy reference가 없어도 Run Metric 검증이 통과할 수 있고,
     실제 PIT Assessment 정책이 Snapshot의 pinned 정책과 연결되지 않음.
   - Observation의 taxonomy concept/unit/context가 선택된 Mapping/Metric과
     호환되는지 검증하는 경로가 보이지 않음.
   - REVOKED Snapshot을 재활성화하지 못하게 하는 lifecycle 상태 전이 검증이 없음.
   - append-only row trigger가 TRUNCATE를 막지 않음.
5. Registry 전용 PostgreSQL 테스트 파일은 5개뿐이다. 이들은 현재 deny 경로와
   몇 가지 제약을 확인하지만, 위의 중요 불변조건 대부분을 보장하지 않는다.

## 1. Registry 19개 테이블 및 ORM/Migration 대조

[`test_fundamental_metric_registry_foundation.py`](../tests/test_fundamental_metric_registry_foundation.py)는 19개 테이블 이름을
정의하고 공용 SQLAlchemy metadata 등록 및 개수를 확인한다. 모델은
[models.py](../app/db/models.py#L607)에서 시작하며, migration의 테이블 목록은
[0007](../alembic/versions/0007_fundamental_metric_registry.py#L16)에 정의되어 있다.
아래 상태는 **정적 소스 대조만** 뜻한다. 각 테이블의 실제 DB PK/FK/UNIQUE/CHECK/
Index/Trigger 설치 상태는 별도로 **NOT_VERIFIED**다.

| 테이블 | 정적 대조 결과 및 핵심 제약 | 상태 |
|---|---|---|
| `metric_registries` | PK `id`; `registry_key` 및 `(id, registry_key)` UNIQUE; 이름/키 CHECK. [모델](../app/db/models.py#L607), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L40) | PARTIALLY_VERIFIED |
| `registry_metrics` | 복합 PK `(registry_id, metric_key)`; Registry FK; 비어 있지 않은 key CHECK. [모델](../app/db/models.py#L624), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L52) | PARTIALLY_VERIFIED |
| `metric_definition_versions` | PK `id`; Registry/Metric 복합 FK; 버전 label 및 identity UNIQUE; 필수 설명·enum CHECK. [모델](../app/db/models.py#L636), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L59) | PARTIALLY_VERIFIED |
| `taxonomy_mapping_versions` | PK `id`; Definition/Registry/Metric FK; version label 및 identity UNIQUE; mapping status CHECK. [모델](../app/db/models.py#L669), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L123) | PARTIALLY_VERIFIED |
| `taxonomy_mapping_concepts` | PK `id`; Mapping Version FK; applicability 및 identity UNIQUE; concept/disposition CHECK. [모델](../app/db/models.py#L690), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L139) | PARTIALLY_VERIFIED |
| `policy_versions` | PK `id`; policy/version label 및 identity UNIQUE; policy 종류, hash pair, 유효기간 CHECK. [모델](../app/db/models.py#L717), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L87) | PARTIALLY_VERIFIED |
| `normalization_versions` | PK `id`; version label 및 identity UNIQUE; 알고리즘/hash 관련 CHECK. [모델](../app/db/models.py#L743), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L108) | PARTIALLY_VERIFIED |
| `registry_snapshots` | PK `id`; Registry FK; Registry/version, Registry/hash, identity UNIQUE; canonicalization/hash profile 및 digest CHECK. [모델](../app/db/models.py#L763), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L161) | PARTIALLY_VERIFIED |
| `registry_snapshot_memberships` | PK `(snapshot_id, metric_key)`; Snapshot, Metric, Definition, Mapping, Normalization 복합 FK; 상태·기간 CHECK 및 버전 UNIQUE. [모델](../app/db/models.py#L786), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L179) | PARTIALLY_VERIFIED; DRAFT 편집 위험 |
| `registry_snapshot_policy_refs` | PK `(snapshot_id, metric_key, policy_id)`; membership 및 policy-version 복합 FK. [모델](../app/db/models.py#L815), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L203) | PARTIALLY_VERIFIED |
| `registry_snapshot_dependencies` | PK `(snapshot_id, metric_key, dependency_metric_key, input_role)`; 같은 Snapshot membership을 가리키는 두 FK; 자기 의존 및 빈 role CHECK. [모델](../app/db/models.py#L829), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L212) | PARTIALLY_VERIFIED; 실행 시 의존성 검증 위험 |
| `registry_approvals` | PK `id`; Policy/Mapping/Membership/superseded-approval FK; 대상 shape, decision, actor, 유효기간, retroactive 및 digest CHECK; idempotency UNIQUE. [모델](../app/db/models.py#L847), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L225) | PARTIALLY_VERIFIED; 쓰기 BLOCKED |
| `registry_evidence` | PK `id`; 상태·hash pair·ACCESS_BLOCKED CHECK; `(evidence_key, artifact_version, evidence_hash)` UNIQUE. [모델](../app/db/models.py#L887), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L261) | PARTIALLY_VERIFIED; 검증 승격 BLOCKED |
| `registry_snapshot_lifecycle_events` | PK `id`; Snapshot 및 관련 Snapshot FK; event type/actor/reason/digest CHECK. 상태 전이 자체의 제한은 현재 확인되지 않음. [모델](../app/db/models.py#L979), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L283) | PARTIALLY_VERIFIED; 쓰기 BLOCKED |
| `fundamental_observation_pit_assessments` | PK `id`; Observation `(id, revision)` 및 Policy FK; 상태/precision/usable time/hash CHECK; assessment revision 및 identity UNIQUE. [모델](../app/db/models.py#L914), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L303) | PARTIALLY_VERIFIED; ELIGIBLE 경로 BLOCKED |
| `registry_evidence_links` | PK `id`; Evidence 및 유형별 target FK; target shape/claim CHECK; 유형별 partial UNIQUE index 7개. [모델](../app/db/models.py#L943), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L331) | PARTIALLY_VERIFIED |
| `feature_run_registry_metrics` | PK `(feature_run_id, metric_key)`; Run/Snapshot 및 Membership 복합 FK, Mapping FK; 승인·상태·effective window Trigger. [모델](../app/db/models.py#L1003), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L374) | PARTIALLY_VERIFIED; 승인 조회 위험 |
| `feature_run_metric_observation_inputs` | PK `(feature_run_id, metric_key, observation_id, observation_revision, input_role)`; 선택 Metric, 기존 Run input manifest, Observation revision, PIT assessment 복합 FK; role CHECK. [모델](../app/db/models.py#L1021), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L387) | PARTIALLY_VERIFIED; 정책/Mapping 연결 위험 |
| `feature_run_derived_metric_inputs` | PK에 출력 Feature, Run, Metric, Observation revision, role 포함; 출력 Feature와 정확한 Metric Observation Input FK. [모델](../app/db/models.py#L1041), [migration](../alembic/versions/0007_fundamental_metric_registry.py#L402) | PARTIALLY_VERIFIED; 파생 의존성 검증 위험 |

### 선언 대조의 공통 관찰

- 19개 테이블 모두 migration의 `_REGISTRY_TABLES` 목록에 들어가며, 그 목록을
  순회해 `BEFORE UPDATE OR DELETE` append-only trigger를 만든다
  ([0007](../alembic/versions/0007_fundamental_metric_registry.py#L423)).
- 모델 및 migration의 컬럼 nullability/PK/FK/UNIQUE/CHECK 정의는 정적 검토에서
  대응되는 것으로 보인다. 단, PostgreSQL catalog와 대조하지 않아 설치 결과는
  **NOT_VERIFIED**다.
- Registry migration에는 DB `server_default`가 보이지 않는다. ORM의
  `default=uuid.uuid4`는 클라이언트 측 기본값이며 DB server default가 아니다.
  raw SQL 경로는 필요한 ID와 timestamp를 명시해야 한다.
- `registry_evidence_links`의 partial unique index들은 모델과 migration 양쪽에
  선언되어 있다. 실제 index 생성 여부/조건식은 **NOT_VERIFIED**다.
- `registry_snapshots.snapshot_hash`가 NULL인 DRAFT 여러 건은 UNIQUE 제약에서
  허용되는 PostgreSQL NULL semantics를 사용한다. 또한 evidence hash가 NULL이면
  `(evidence_key, artifact_version, evidence_hash)` UNIQUE가 중복을 차단하지
  않는다. 미해시 Evidence의 중복 방지가 요구사항이라면 별도 정책/테스트가
  필요하다.
- nullable 컬럼이 포함된 Membership의 추가 UNIQUE들은 NULL을 서로 같은 값으로
  취급하지 않는다. 다만 기본 PK `(snapshot_id, metric_key)`가 snapshot 내 한
  Metric membership만 허용하므로 현재 그 PK가 중복 membership 방지의 핵심이다.

## 2. 기존 데이터 및 revision 호환성

### Feature Run

- 0007은 기존 `feature_runs`에 nullable `registry_snapshot_id`와
  `replay_of_run_id`를 추가하고 `(id, registry_snapshot_id)` identity를 둔다.
  기존 행은 두 컬럼이 NULL로 남는 설계다. 관련 ORM 정의는
  [FeatureRunRecord](../app/db/models.py#L240)이며 Registry 기초 테스트는 두 컬럼이
  nullable임을 확인한다.
- 따라서 기존 Price-only Run은 Registry Snapshot 없이 기존 price 입력 경로를
  사용할 수 있도록 설계되어 있다. 실제 기존 행, 기존 쿼리 및 PostgreSQL migration
  결과를 확인하지 않았으므로 실제 데이터 호환성은 **PARTIALLY_VERIFIED**다.
- Registry가 지정된 Run은 현재 ACTIVE Snapshot이 아니면 삽입이 거부된다.
  Registry 미지정 Run은 이 검증을 건너뛰는 구조다.

### Fundamental Observation

- 0004의 Observation Revision은 `id`가 각 immutable row의 PK이고 `revision` 및
  `supersedes_id`가 논리적 lineage를 나타낸다. 후속 revision은 이전 revision을
  가리키고, 같은 논리 fact identity를 유지하며 revision이 1 증가하고
  `available_at`이 과거로 이동하지 않는지 trigger가 확인한다
  ([0004](../alembic/versions/0004_fundamental_data.py#L235)).
- 0007의 `uq_fundamental_observations_id_revision`은 기존 Observation 의미를
  바꾸지 않는다. `(id, revision)` 복합 FK의 PostgreSQL 참조 대상으로 필요한
  UNIQUE key를 제공한다. 수정된 migration은 이 UNIQUE를 PIT Assessment 생성 전에
  만들고, Run input FK도 `(observation_id, observation_revision)`에서
  `(id, revision)` 순서로 연결한다
  ([0007](../alembic/versions/0007_fundamental_metric_registry.py#L303),
  [Run input FK](../alembic/versions/0007_fundamental_metric_registry.py#L387)).
- 0007은 `fundamental_observations`의 기존 값이나 기존 `pit_usable_at` 값을
  갱신하는 DML을 포함하지 않는다. 실제 데이터 보존/constraint 적용은
  DB에 접속하지 않아 **NOT_VERIFIED**다.
- 기존 `feature_run_fundamental_inputs`의 revision 검증과 cutoff/entity/Asset
  매핑 trigger는 계속 사용된다. Registry Run에서는 추가 metric-role bridge가
  요구되며, 기존 미고정 Run의 입력 경로는 유지된다.
- 0007 `downgrade()`는 Registry audit history를 보존해야 한다며 명시적으로
  예외를 발생시키는 forward-only 설계다
  ([downgrade](../alembic/versions/0007_fundamental_metric_registry.py#L979)).

## 3. PIT 및 Run 입력 무결성

### 확인된 보호

- PIT Assessment는 exact Observation ID/revision 및 Policy Version을 참조한다.
  Assessment trigger는 정책이 PIT 유형인지 확인하고, `ELIGIBLE`은 평가 시점에
  effective APPROVE가 존재해야 하도록 한다
  ([PIT trigger](../alembic/versions/0007_fundamental_metric_registry.py#L548)).
- `ELIGIBLE`은 second-precision의 `pit_usable_at`과 availability basis를 요구하며,
  미적격 상태는 `pit_usable_at IS NULL`이어야 한다.
- Registry Historical input은 특정 Assessment ID를 요구한다. Assessment가
  해당 Observation revision과 일치하고 `ELIGIBLE`이며 `pit_usable_at <=
  data_cutoff_at`이고, 해당 PIT policy가 cutoff 시점에 effective APPROVE 상태인지
  확인한다 ([input trigger](../alembic/versions/0007_fundamental_metric_registry.py#L851)).
- Observed input은 Assessment ID를 가질 수 없고 `available_at <= cutoff`를
  만족해야 한다. Observation이 직접 Asset에 연결되었거나 entity-to-Asset mapping이
  cutoff에 유효해야 한다.
- Registry Fundamental input은 기존 `feature_run_fundamental_inputs` exact
  observation revision을 재사용하고, Registry run의 기존 input에는 metric-role
  bridge row를 요구하는 deferred constraint trigger가 있다
  ([bridge trigger](../alembic/versions/0007_fundamental_metric_registry.py#L918)).

### 위험 및 미검증

1. **RISK — PIT 정책과 Snapshot pinning 불일치 가능성.** Run Metric 검증은
   `registry_snapshot_policy_refs`에 해당 metric의 row가 *있으면* 그 정책 승인만
   확인한다. 필요한 policy ref가 아예 없는 경우 이를 필수로 만들지 않는다.
   개별 Observation PIT    Assessment의 policy는 effective APPROVE인지 확인하지만,
   그 policy가 Run의 Snapshot/Metric에 pin된 policy인지 비교하지 않는다.
   따라서 현재 deny gates가 해제되면 승인된 다른 PIT policy의 Assessment가
   Snapshot의 policy reference와 일치하지 않아도 구조상 연결될 수 있다.
2. **RISK — Assessment 평가 시각과 과거 cutoff.** 입력 trigger는
   `pit_usable_at <= cutoff`를 확인하지만 `assessed_at` 또는 `recorded_at`이
   cutoff보다 뒤인지 제한하지 않는다. 사후에 작성된 assessment를 과거 시점의
   Run에서 사용할 수 있는 의미가 허용되는지 명시적으로 결정하고, 허용되지
   않는다면 시각 검증을 추가해야 한다. Assessment 생성 시 policy 승인 기간은
   `assessed_at`과 비교하지만 Policy Version 자체의 effective 기간은 그 시점과
   비교하지 않는다. Run 시점에는 policy와 approval 기간을 모두 cutoff와
   비교하므로, 두 시점의 정책 적용 규칙을 명시할 필요가 있다.
3. **RISK — Metric/Mapping과 실제 Observation concept의 호환성.** Run Metric은
   membership의 definition/mapping/normalization ID와 일치하는지 검사하지만,
   Observation의 taxonomy, `xbrl_concept`, unit, currency, period, context/dimensions
   및 filing vintage가 선택된 Mapping Concept/Definition에 부합하는지 확인하는
   trigger 경로가 보이지 않는다. PK/FK만으로는 source Observation의 경제적
   의미가 선택 Metric과 맞는지 보장하지 않는다.
4. **RISK — Snapshot dependency 실행 검증 부재.** `registry_snapshot_dependencies`
   는 같은 Snapshot의 Membership 두 개를 연결하고 직접 자기 참조만 금지한다.
   Run 시 필수 dependency 충족, `input_role`의 정의된 dependency와의 일치, 다단계
   순환 의존 방지 또는 derived output formula/lineage 일치를 검사하는 경로가
   확인되지 않았다. `feature_run_derived_metric_inputs`는 exact input/output FK는
   제공하지만 업무상 dependency 검증을 대신하지 않는다.
5. **PARTIALLY_VERIFIED — Content digest.** PIT Assessment의
   `content_sha256`는 nullable이고, 값이 있을 때만 형식을 검사한다. 구현 동결 문서는
   assessment content digest 보관을 명시하므로, ELIGIBLE에 digest가 반드시 필요한지
   정책 결정을 해야 한다.
6. 기존 Observation의 `pit_usable_at` 및 Registry Assessment의 실제 row가 NULL/
   미생성 상태인지 DB에서 조회하지 않았으므로 런타임 상태는 **NOT_VERIFIED**다.

## 4. 승인, Snapshot 및 append-only 안전성

### 현재 fail-closed 경로

- Repository의 `record_approval()` 및
  `append_snapshot_lifecycle_event()`는 trusted authentication/target-scoped
  authorization이 없으면 항상 거부한다
  ([repository](../app/services/fundamental_metric_registry_repository.py#L35)).
- Migration은 `registry_approvals` 및 lifecycle event INSERT를 DB trigger에서
  거부하고, snapshot hash의 non-NULL 쓰기와 Evidence의 VERIFIED 승격도 거부한다
  ([deny triggers](../alembic/versions/0007_fundamental_metric_registry.py#L423)).
- Hash 함수는 RFC 8785 준수 구현이 선택/검증되기 전까지 예외를 발생시킨다
  ([hash module](../app/services/registry_snapshot_hash.py#L1)).
- 승인 INSERT 차단, lifecycle INSERT 차단, hash/evidence 승격 차단, 승인 없는
  `APPROVED` membership 거부는 Registry PostgreSQL 테스트의 일부에서 확인하도록
  작성되어 있다. 이는 **현재 비활성 상태가 유지되는지**를 검증할 뿐, 승인/활성
  positive path의 안전성을 검증하지 않는다.

### 활성화 이전에 해결할 위험

1. **RISK — REVOKE_APPROVAL가 이전 APPROVE를 무효화하지 않음.** Run Metric
   validation은 target에 대해 effective한 `decision = 'APPROVE'` row가 하나라도
   있는지를 확인한다. `REVOKE_APPROVAL`을 찾거나 `supersedes_approval_id` chain을
   따라 최신 유효 결정을 판별하지 않는다. 따라서 승인 쓰기가 허용될 경우, 기존
   APPROVE가 유효기간상 남아 있는 상태에서 취소 이벤트를 추가해도 이전 APPROVE가
   계속 통과할 수 있다. `supersedes_approval_id`가 동일 target을 가리키는지도
   검증되는 경로가 확인되지 않았다.
2. **RISK — REVOKED Snapshot terminal 보장 부재.** event CHECK는
   `REACTIVATE`를 허용하며 `registry_snapshot_is_active()`는 최신 event가
   `ACTIVATE` 또는 `REACTIVATE`이면 active로 판정한다
   ([active function](../alembic/versions/0007_fundamental_metric_registry.py#L535)).
   `REVOKE` 이후 `REACTIVATE`를 금지하는 상태 전이 검증은 확인되지 않았다.
   지금은 모든 lifecycle INSERT가 거부되어 실제 재활성화 경로는 **BLOCKED**지만,
   이 거부만 제거하면 [구현 동결 문서의 “REVOKED는 terminal” 규칙](./SEC_FUNDAMENTAL_REGISTRY_V1_IMPLEMENTATION_FREEZE.md#L193)을 보장하지 못한다.
3. **RISK — Hash 없는 Snapshot 활성화 방지 조건이 없음.** 현재 non-NULL hash를
   만들 수 없고 lifecycle event도 못 쓰므로 운영 불가 상태다. 하지만 active 판정
   함수 자체는 Snapshot hash/evidence/approval completeness를 확인하지 않는다.
   향후 lifecycle write gate를 열 때 활성화 transition이 full gate를 검증하도록
   먼저 구현해야 한다.
4. **RISK — ACTIVE Snapshot 단일성 및 시점 의미.** `registry_snapshot_is_active()`
   는 `recorded_at DESC, id DESC`로 최신 event를 선택한다. Registry별 동시 활성화
   serialize/단일 ACTIVE를 보장하는 잠금 또는 제약은 현재 확인되지 않았다.
   event의 `recorded_at`은 입력값이고 단조 증가 검증도 보이지 않는다. 또한 Run의
   과거 `data_cutoff_at`과 Snapshot 활성화 event의 시각을 비교하지 않고 현재
   lifecycle 상태를 사용한다. 과거 cutoff Run이 나중에 활성화된 Snapshot을 쓸 수
   있는지 정책을 결정해야 한다.
5. **RISK — DRAFT membership 수정 불가.** Migration은 `registry_snapshot_memberships`
   를 포함해 19개 테이블 모두 UPDATE/DELETE를 거부한다. 반면 [구현 동결 문서](./SEC_FUNDAMENTAL_REGISTRY_V1_IMPLEMENTATION_FREEZE.md#L193)는
   DRAFT membership은 편집 가능하다고 정의한다. membership의 PK가
   `(snapshot_id, metric_key)`이므로 한 번 잘못 넣은 Draft membership을 같은
   Snapshot에서 교체하기도 어렵다. DRAFT만 제한적으로 편집 가능하게 하거나,
   새 Draft Snapshot을 만드는 운영 절차를 명시적으로 선택해야 한다.
6. **RISK — TRUNCATE 보호 및 DB 권한 미확인.** row-level `BEFORE UPDATE OR DELETE`
   trigger는 일반 UPDATE/DELETE를 차단하지만 PostgreSQL TRUNCATE를 막지 않는다.
   해당 Registry 테이블에 TRUNCATE/DDL 권한이 없는 별도 DB role을 사용하는지
   확인되지 않았다. 운영 append-only 보장을 DB role 권한 분리와 함께 검증해야 한다.
7. **PARTIALLY_VERIFIED — Snapshot의 정확한 policy ref 완전성.** Snapshot policy
   refs의 개별 FK는 정책 버전 정합성을 보장하지만, 각 Metric Definition이 요구하는
   모든 정책이 Snapshot에 포함되어야 한다는 completeness 제약은 확인되지 않았다.
   현재 Feature Run validator는 없는 policy ref를 실패로 처리하지 않는다.

## 5. 테스트 커버리지 및 누락

### 코드에서 확인한 테스트

- [`test_fundamental_metric_registry_foundation.py`](../tests/test_fundamental_metric_registry_foundation.py)에는 4개 테스트가 있다.
  19개 metadata table 등록, Feature Run 두 optional FK, approval effective-range
  선언 및 fail-closed API/hash를 확인한다.
- [`test_fundamental_metric_registry_postgres.py`](../tests/test_fundamental_metric_registry_postgres.py)에는 5개 PostgreSQL 테스트가 있다.
  approval/lifecycle/hash/evidence deny, policy effective range 한 사례, Snapshot
  header UPDATE 거부, lifecycle event가 없는 Snapshot ID로 Run 삽입 차단 및 승인
  없는 APPROVED membership 거부를 확인한다. Run 테스트는 실제 DRAFT Snapshot
  row를 만들지 않는다.
- 기존 [Fundamental 테스트](../tests/test_fundamental_repository.py)는 revision/supersedes, Observation append-only,
  Run input revision/cutoff, 기존 PIT 값 제약을 일부 확인한다.
- [Price Feature 테스트](../tests/test_feature_repository.py)는 기존 Feature Run 입력 및 재현 결과 경로를 검사한다.
- 실제 Registry PostgreSQL 테스트와 DB catalog 검증은 이번 감사에서 실행하지
  않았다. DB에 migration이 설치되어 있는지와 테스트 fixture의 PostgreSQL 상태도
  **NOT_VERIFIED**다.

### 우선순위가 높은 추가 테스트

**P0 — 차단 해제 전 필수**

1. 격리 PostgreSQL에서 0001→0007 migration 후 19개 테이블, PK/UNIQUE/FK/CHECK,
   partial indexes, append-only/deny/validation triggers를 catalog introspection으로
   확인한다. 0007 FK의 `(id, revision)` 참조 순서와 실제 unique key도 확인한다.
2. Observation ID는 같고 revision이 다른 잘못된 PIT/Run-input FK 조합, 없는
   Observation/Policy/Metric/Mapping/Snapshot 및 중복 membership/approval/evidence
   link를 각각 거부하는 DB 테스트를 추가한다.
3. 모든 append-only table의 UPDATE/DELETE를 확인하고, 권한 분리 또는 TRUNCATE
   trigger로 TRUNCATE도 거부되는지 확인한다.
4. Approval positive/revoke 경로를 활성화하기 전, APPROVE 후 REVOKE가 기존
   approval을 즉시 무효화하는지, supersedes target이 정확히 일치하는지,
   `[effective_from, effective_until)` 시작/끝 경계가 적용되는지 테스트한다.
5. Snapshot DRAFT→ACTIVE→SUPERSEDED→REACTIVATE 및 REVOKED terminal 경로,
   hash/evidence/approval gate, Registry별 동시 활성화, 실패 rollback을 테스트한다.
6. Snapshot policy ref 누락/불일치, PIT Assessment가 다른 정책으로 생성된 경우,
   assessment 시각이 cutoff보다 뒤인 경우를 Run에서 거부하는지 테스트한다.
7. Observation taxonomy/concept/unit/period/context/vintage와 selected Mapping/
   Definition의 부합성 및 dependency `input_role`/required edges/cycle을 검사한다.

**P1 — 호환성/회귀**

1. 실제 기존 데이터가 있는 허가된 격리 DB에서 nullable Snapshot/replay FK를 가진
   Price-only Run과 Fundamental legacy input이 그대로 읽히고, Registry-null 경로가
   유지되는지 확인한다. 데이터 변경 없이 migration 전후 row count 및 핵심
   Observation revision/hash를 비교한다.
2. replay의 exact input/version manifest와, replay output을 production consumer가
   사용할 수 없는 정책을 테스트한다.
3. 0007 이후 전체 기존 Price Feature, Fundamental Observation/Entity/Asset Mapping,
   Collection Store/Payload Manifest 테스트를 회귀 실행한다.

**P2 — 증거 및 버전**

1. Snapshot hash canonicalization vector, content changes, deterministic output,
   duplicate hash/label 처리.
2. Evidence의 hash 없는 중복 정책과 Evidence link partial unique edge cases.
3. Eligible PIT Assessment의 evidence/digest completeness 및 reassessment revision.

## 6. 최종 판정과 권고

| 항목 | 판정 |
|---|---|
| 19개 ORM 모델과 migration 선언 | PARTIALLY_VERIFIED — 정적 소스 대조 완료, 실제 DB catalog 미확인 |
| 0007의 Observation 복합 FK 생성 순서 | VERIFIED — source에서 unique가 두 FK 생성 전에 정의됨; DB migration 결과 NOT_VERIFIED |
| 기존 nullable Feature Run 호환성 | PARTIALLY_VERIFIED — 모델/DDL은 nullable; 실제 행 검증 없음 |
| Observation revision/supersedes 의미 보존 | VERIFIED — 0007은 의미를 바꾸지 않고 참조용 composite UNIQUE를 추가 |
| PIT exact Observation revision/cutoff 기본 검증 | PARTIALLY_VERIFIED — trigger 존재; 실제 DB 실행 및 assessment-time/policy pinning 누락 |
| 승인·활성화·hash/evidence 승격 | BLOCKED — 현재 fail-closed이며 positive path 미구현 |
| append-only | PARTIALLY_VERIFIED — UPDATE/DELETE trigger 선언; TRUNCATE/권한 경계 미검증, Draft 편집 요구와 충돌 |
| 사용자 보고 전체 159개 테스트 | NOT independently verified — 이번 감사에서 pytest를 실행하지 않음 |
| 운영 PostgreSQL의 현재 schema/data/revision | NOT_VERIFIED — DB 접속 금지 조건에 따라 조회하지 않음 |

다음 단계는 DB 권한과 isolated PostgreSQL 환경을 별도로 확인한 뒤, 승인/활성화
기능을 열기 전에 P0 항목을 해결하고 catalog/negative-path/positive-path 테스트를
추가하는 것이다. 특히 승인 revoke semantics, Snapshot lifecycle terminality,
Snapshot-pinned PIT policy, Mapping-to-Observation compatibility를 먼저 닫아야
한다. 이번 감사에서는 migration, model, tests 또는 기존 문서를 수정하지 않았다.
