# Benchmark 제작 및 실행 통합 완료 보고 (T066)

- 작성: 2026-12-31 (KST). §1–§4가 검증한 코드·자산: `dff11f87d`. 그 뒤의 E01 자산 제거와 재검증은 §6에 있다.
- 관문 정의: [착수 문서 §완료 판정](../../../kickoff/benchmark-case-generation.md#완료-판정), 기준: [spec.md](../spec.md) SC-001–SC-010

## 최종 판정: `PASS`

B01–B09를 모두 통과했다. 공식 사례는 10개 유형, 29개다. 예외 승인은 없다. 남은 제한은 §4에 적었다.

## 1. 관문별 증거

| 관문 | 결과 | 확인한 내용 | 증거 |
| --- | --- | --- | --- |
| B01 구성 | 통과 | 유형 10개, 승인 사례 29개(`cluttered-space` 2개, 나머지 3개씩), 승인 대기 0 | [official-revalidation.md](official-revalidation.md), `benchmark/catalog.yaml` |
| B02 대표성 | 통과 | 유형마다 사용자 실화면 승인. `open-space`·`tabletop`을 뺀 8개 유형의 대표 사례는 직접 연결이 의도한 충돌로 막힘. `open-space` 3개는 직접 연결이 유효함 | §2, 사례별 `approval.yaml`, `benchmark/validation/` |
| B03 데이터 | 통과 | 참조 파일 누락과 해시·식별자 불일치 0, 장면·끝점·목표 Pose 검증 실패 0 | `test_benchmark_official.py`, [regression.md](regression.md) T064 |
| B04 경로 | 통과 | Core 구간 검사와 조밀 검증의 위반·미완료 0. 최소 여유 거리는 모두 0.02 m 이상 | 사례별 `validation.yaml`, [regression.md](regression.md) T064 |
| B05 실행 | 통과 | 29개 모두 기구학적 재생과 물리 기반 실행 `PASS`. 금지 접촉 0, 최종 관절 오차 최대 0.0259 rad(기준 0.03) | 사례별 `validation.yaml` |
| B06 GUI | 통과 | 사용자가 29개를 두 모드로 실행하고 전환·제어·오류 표시를 확인. Windows 자동 시험 30/30 | [windows-checklist.md](windows-checklist.md), [regression.md](regression.md) T062 |
| B07 교체 | 통과 | 활성 참조의 E01 사례 ID·경로 0. 보존 파일 59개의 해시 변화 0 | [e01-inventory.md](e01-inventory.md), `test_e01_active_refs.py` |
| B08 회귀 | 통과 | Ubuntu 1,833/1,833, skip 0(착수 때 1,461/1,461). 이름이 없어진 시험 17개는 모두 대신하는 시험이 있음 | [regression.md](regression.md) T061, [e01-inventory.md](e01-inventory.md) §6 |
| B09 재현 | 통과 | 깨끗한 작업 트리에서 공식 사례 29개를 다시 검증해 저장 기록과 차이 0 | [regression.md](regression.md) T064 |

오프라인 제작 도구와 OMPL 없이 Core와 공식 사례 실행이 동작함은 `test_dependency_direction.py`(import 검사)와
`test_runtime_without_ompl.py`(OMPL을 막고 실행)가 확인한다(SC-009).
충돌 정책과 허용차 파일의 해시는 착수 때([preflight.md](preflight.md))와 같다.

## 2. 유형별 승인

일시는 각 `approval.yaml`의 `decided_on`(KST)이다. 결정 원문과 수정·교체 기록도 사례 폴더에 있다.

| # | 유형 | 승인 사례(굵은 글씨는 대표) | 승인 일시 | 승인 전 수정·교체 |
| --- | --- | --- | --- | --- |
| 01 | `open-space` | **`short-move`**, `long-move`, `large-pose-change` | 2026-12-22 15:01, `large-pose-change`는 16:03 재승인 | `large-pose-change`는 첫 승인 뒤 수정 2회 |
| 02 | `single-obstacle` | **`box-side-detour`**, `cylinder-detour`, `box-overpass` | 2026-12-22 15:46 | 세 사례 모두 수정 2회 |
| 03 | `barrier` | **`around-edge`**, `over-barrier`, `alternative-side` | 2026-12-22 16:24, `alternative-side`는 16:13 | `around-edge`, `over-barrier` 수정 1회 |
| 04 | `cluttered-space` | **`under-board-over-box`**, `between-objects-around-post` | 2026-12-22 18:58 | 첫 후보 세 개를 모두 교체 |
| 05 | `tabletop` | **`below-to-above`**, `object-detour`, `table-approach` | 2026-12-22 19:31, `table-approach`는 19:49 | `table-approach` 수정 1회 |
| 06 | `shelf` | **`outside-to-compartment`**, `inter-level-move`, `retract-and-reach` | 2026-12-22 20:34, 나머지 두 개는 20:57 | `inter-level-move`, `retract-and-reach` 수정 1회 |
| 07 | `narrow-passage` | **`through-passage`**, `enter-passage`, `directional-passage` | 2026-12-22 21:46 | 없음 |
| 08 | `container` | **`outside-to-inside`**, `inside-to-outside`, `different-approach` | 2026-12-22 22:25 | 없음 |
| 09 | `self-collision` | **`fold-to-unfold`**, `posture-transition`, `different-link-interaction` | 2026-12-22 23:08 | 없음 |
| 10 | `ground` | **`low-to-high`**, `ground-avoidance`, `low-reach-transition` | 2026-12-22 23:36, `low-reach-transition`은 23:50 | `low-reach-transition` 수정 1회 |

전체 사례의 최종 Windows 확인은 2026-12-31 18:29에 끝났고, `ground`와 실행 제어는 18:34에 다시 확인했다.

**예외 승인**: 없음. 기구학 전용(`approved_kinematic_only`) 사례는 0개다.

## 3. 실패와 미실행

**실패했다가 해결한 것**

- 교체된 `cluttered-space` 후보 세 개(`clutter-to-clutter`, `different-route`, `multi-obstacle-detour`)는 기록만 남아 있고 카탈로그에
  없다.
- Ubuntu 시험 두 개(`test_silent_connection_gives_way_to_another_app`, `test_responses_keep_the_received_order`)가 가끔 실패했다.
  원인은 시험 쪽 문제였고 시험을 고쳤다. 서비스 코드는 바꾸지 않았다.

**원인을 모르는 것**

- 2026-12-21 Windows 첫 전체 실행에서 시험 두 개가 실패했다(장면 전환 중 앱 `TIMEOUT`, 앱 종료 때 `bye` 미수신). 그 뒤 두 번의
  전체 실행(2026-12-21, 2026-12-31)에서는 통과했다([windows-foundation.md](windows-foundation.md)).

**실행하지 않은 것**

- "기구학 전용" 표시의 실화면 확인. 해당하는 공식 사례가 없어 단위 시험으로만 확인했다.
- 저장소 밖에 있는 E01 원본과의 대조. 이 기능은 저장소 안의 보존 파일만 해시로 확인했다.
- Core 계산 성능의 별도 측정. 이 기능은 충돌·기구학·재생 계산 코드를 바꾸지 않았다. Windows 갱신 속도와 반응 시간은 자동 시험의
  기준을 통과했다.

## 4. 제한

- 경로가 유효하다는 판정은 검사한 표본에 한정된다(`docs/requirements.md CON-003`).
- `self-collision`의 `fold-to-unfold`와 `posture-transition`은 최소 여유 거리가 기준 0.02 m와 거의 같다(각각 1.4 nm, 7.6 nm 위). 모델이나 충돌
  정책이 바뀌면 가장 먼저 기준을 벗어날 수 있다.
- 막힌 사례 26개는 모두 첫 시도(RRT-Connect, seed 101)에서 경로를 찾았다. PRM은 도구 시험과 환경 확인에서만 실행됐다.
- 로봇 모델, 충돌 정책, 허용차 파일이 바뀌면 29개 모두 로드가 거부된다. 다시 검증하고 승인해야 한다.
- 제작 중간 기록(`experiment/`)과 실행 기록(`runs/`)은 Git에 없다. 저장소만 받으면 승인 자산과 검증 기록은 있지만 탐색 시도의 원본
  로그는 없다.
- 같은 후보를 다시 탐색하면 작업 폴더의 이전 기록을 덮어쓴다. 그래서 수정 전 후보의 탐색 시도 기록은 남아 있지 않다. 채택된 경로의
  탐색 기록은 사례별 `validation.yaml`에 모두 있다.
- 사례별 `validation.yaml`은 커밋 전 작업 트리에서 만들어 `git_dirty: true`다. 깨끗한 트리에서 다시 검증한 결과는 이 기록과 같다.

## 5. 남은 일

없음. 로드맵의 "E01 자산 제거" 항목은 2026-12-31에 끝난 상태로 바꿨다(커밋 `adada882c`).

## 6. E01 자산 제거 (T070–T078)

`docs/decisions.md DEC-006`에 따라 E01 변환 자산과 전용 도구·시험을 현재 파일에서 제거했다. §1의 B07에 적힌 "보존 파일 59개"와
`test_e01_active_refs.py`는 이때 함께 제거됐다. 제거 뒤 최종 판정은 `PASS`로 같다.

| 확인 | 결과 | 증거 |
| --- | --- | --- |
| 제거 | 파일 78개. `benchmark/`, `configs/`, `core/`, `visualization/`, `tests/`의 E01 언급 0건 | [e01-inventory.md](e01-inventory.md) §7 |
| 복원 | 자산·도구 59개가 커밋 `deb9bfbef`에 해시까지 같게 있음 | 같은 §7 |
| Ubuntu 전체 시험 | 1,741개 통과, 실패·skip 0. 줄어든 시험은 모두 설명됨 | [regression.md](regression.md) T076 |
| 공식 사례 재검증 | 29개 MATCH, 차이 0 | 같은 T076 |
| Windows 전체 시험 | 30개 모두 통과. 1개는 다른 창이 화면을 가려 두 번 실패했고, 화면을 비운 뒤 통과 | [regression.md](regression.md) T077 |

**제한**

- `tests/perf/`의 입력이 공식 사례로 바뀌어 4단계 측정값과 직접 비교할 수 없다. 같은 입력의 재측정은 커밋 `deb9bfbef`에서 한다.
- 바꾼 측정 도구는 기능 비교와 작업량만 확인했다. 시간·메모리 측정(`bench.py`, `memory.py`, `memdiag.py`)은 이 단계에서 실행하지 않았다.
  그 뒤 공식 사례로 4단계를 다시 측정해 통과했고 `memory.py`는 지웠다([재측정 기록](../../004-core-optimization/validation/official-benchmark.md)).
- 2~4단계 `specs/`와 `kickoff/`에서 제거한 파일을 가리키는 링크는 끊어진다.
- 화면을 비운 상태의 재실행은 `win_display.py`만 했다.
