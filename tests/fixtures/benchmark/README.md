# Benchmark 시험 fixture (T013)

형식은 `specs/002-benchmark-path-execution/contracts/benchmark-trace.md`, 판독·변환·비교 규칙은 research R1–R3를 따른다.

## `source/` — 합성 원본

`E1-fixture-manifest-revised-core/1` 형식의 작은 manifest와 원본 JSON이다. 실제 원본 저장소 없이 판독·변환 규칙을 시험한다.

| 파일 | 내용 |
| --- | --- |
| `source.yaml` | SourceDataset. `manifest_path`는 저장소 루트 기준, `manifest_sha256`은 `manifest.json`의 SHA-256 |
| `manifest.json` | 성능 사례 3개(DEV 2, SCREEN 1)와 기능 사례 2개. 각 원본 파일의 SHA-256 |
| `performance/DEV-FIX-CLEAR-simple.json` | Home 자세, forearm 캡슐 위 50 mm 상자 → 끝점 `VALID` |
| `performance/DEV-FIX-NEAR-simple.json` | Home 자세, forearm 캡슐 위 1 mm 상자 → 끝점이 Core margin(2 mm) 안 |
| `performance/SCREEN-FIX-simple.json` | 선택되지 않아야 하는 SCREEN 사례 |
| `functional.json` | `EDGE-HIT-OBS-fixture`(10 mm 겹친 상자, 범주 `OBS`), `NEAR-CONTACT-SELF-fixture`(장면 없음) |

- 로봇 충돌 형상과 베이스 원통(`scene.geometry`)은 실제 원본 `DEV-OBS-MULTI-complex.json`의 공개 `geometry`에서 장애물 항목만 빼고 옮겼다.
- 성능 원본에는 공개 필드가 아닌 `seed`, 기능 원본에는 `witness`(최상위)가 있다. 투영 결과에 남지 않아야 한다.
- 장애물 위치의 근거: Home에서 forearm 캡슐 중심 (-0.007, 0.2, 0.588), 축 y, 반지름 0.038(`tests/fixtures/scenes/README.md`).
  상자 아랫면 z = 0.626 + 간격이므로 캡슐과의 거리가 간격과 같다.

판독 실패 변형(manifest SHA 불일치, manifest 없음, 개별 원본 SHA 불일치, 개별 원본 파일 없음, 금지 키, `base_proxy` 크기 다름,
지원하지 않는 장애물 `type`, 로봇 형상 다름)은 `tests/_benchmark_fixture.py`가 이 폴더를 임시 폴더로 복사한 뒤 고치고 SHA-256을 다시 맞춰 만든다.

## `scenes/` — 재검증 비교 규칙 시험용 장면 (T016)

`box_clear`(거리 50 mm), `box_near`(1 mm, margin 안), `box_contact`(−10 mm, 겹침). 같은 상자 구성이다.
