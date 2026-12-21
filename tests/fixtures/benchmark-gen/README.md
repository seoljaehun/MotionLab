# Benchmark 제작·카탈로그 시험 자산 (specs/005-benchmark-case-generation)

## `catalogs/` — 시험 카탈로그 (T007)

`build_catalogs.py`가 만든다. 직접 고치지 않고 스크립트를 고쳐 다시 만든다.

```bash
PYTHONPATH=core /home/seolj/miniforge3/envs/motionlab/bin/python tests/fixtures/benchmark-gen/build_catalogs.py
```

형식은 `specs/005-benchmark-case-generation/contracts/catalog-format.md`다. 카탈로그 파일 옆의 `scenes/`·`cases/`만 참조할 수
있다(spec FR-024). 유형 정의는 공식 `benchmark/types.yaml`을 그대로 가리킨다.

### 장면과 경로

Home은 `ur5e.xml` keyframe `home`, Home TCP는 World `(-0.134, 0.492, 0.488)` m다(`tests/fixtures/paths/README.md`).

- `scenes/open-space-home.yaml`: 장애물 없음, 초기 자세 Home.
- `scenes/single-obstacle-arc-box.yaml`: 반변 0.05 m 상자 하나. 중심은 Home TCP를 World z축(shoulder_pan 축)으로 0.6 rad 돌린
  위치다. pan만 +1.0 rad 이상 도는 직접 연결은 pan +0.6 rad 부근에서 손목이 상자를 지나므로 막힌다. 참조 경로는 shoulder_lift를
  −1.9(또는 −2.2) rad로 젖혀 TCP를 올리고 당긴 뒤 돌고, 다시 내린다.

| 사례 | 목록 | 참조 경로 | 직접 연결 |
| --- | --- | --- | --- |
| `open-space/pan-left` | 공식 | Home → pan +0.5 | `VALID` |
| `open-space/wrist-turn` | 공식 | Home → pan −0.4, wrist_1 −0.3, wrist_3 +0.5 | `VALID` |
| `single-obstacle/arc-detour` | 공식 | Home → lift −1.9 → pan +1.2 → lift Home | `BLOCKED` |
| `single-obstacle/arc-detour-high` | 공식 | Home → lift −2.2 → pan +1.0 → lift Home | `BLOCKED` |
| `single-obstacle/arc-review` | 검토(`pending`) | Home → lift −1.9 → pan +1.4 → lift Home | `BLOCKED` |

스크립트가 Core로 구하는 값은 식별자와 정의값뿐이다: 장면 ID, 파일 SHA-256, 목표 TCP Pose(정의상 FK(`reference_goal_q`)), 기존 규칙
(`constant_joint_speed` 0.5 rad/s, 최소 0.1 s)의 `times`. 참조 경로의 각 구간이 Core 구간 검사 `VALID`이고 직접 연결의 판정이 위 표와
같은지는 만들 때 확인만 한다(시험 자산의 전제이며, 시험의 기대값이 아니다). `validation.yaml`은 자리 표시 기록이고, `approval.yaml`의
결정 원문은 "시험 카탈로그 자산(사용자 결정 아님)"이다.

### 카탈로그 파일

| 파일 | 내용 | 기대 |
| --- | --- | --- |
| `catalog.yaml` | 공식 사례 4개(유형 2개) | 오류 없음 |
| `review.yaml` | 검토 후보 1개 | 오류 없음. 함께 읽으면 `single-obstacle` 사례 3개 |
| `review-only.yaml` | 공식 사례 없음 | 검토 목록과 함께 읽으면 후보 1개만 |
| `err-*.yaml`(항목) | 첫 항목 하나만 잘못됨, 둘째 항목(`open-space/wrist-turn`)은 정상 | 기대 code·필드는 `tests/unit/test_benchmark_catalog.py` 표 |
| `err-file-*.yaml` | 파일 전체 오류(중복 키, 알 수 없는 키, 형식 이름, 유형 파일 없음) | 오류 항목 하나 |
| `review-err-*.yaml` | 검토 목록의 `approved` 항목, 공식 목록과 겹치는 사례 | 해당 항목 오류 |
| `windows-errors.yaml` | 정상 2개(`open-space/pan-left`, `single-obstacle/arc-detour`)와 오류 4개(`open-space/err-missing` 없는 파일, `err-scene-id` 장면 ID, `err-sha` 해시, `err-policy` 충돌 정책 해시) | Windows 시험 `tests/windows/win_benchmark.py`가 `tests/windows/service-errors.yaml`로 읽음 |
| `experiment/validation.yaml` | `scenes/`·`cases/` 밖 파일 | `err-ref-experiment`·`err-ref-dotdot`의 참조 대상(파일은 있으나 위치 때문에 거부) |

밖을 가리키는 심볼릭 링크는 Git·Windows 공유에서 다루기 어려워 시험이 임시 폴더에 복사해 만든다.

해시는 원본 모델(`ur5e.xml`)·`configs/collision/default.yaml`·`configs/validation/tolerances.yaml`에 묶여 있다. 이 파일들이 바뀌면
`identity` 불일치로 모든 항목이 오류가 되므로 스크립트를 다시 실행한다.
