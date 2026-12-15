# Benchmark 재검증 보고 (E01 v6 → MotionLab Core)

`python -m motionlab_benchmark.revalidate`가 만든 파일이다. 직접 고치지 않는다. 형식과 규칙은
`specs/002-benchmark-path-execution/contracts/benchmark-trace.md`, research R1–R3를 따른다.
재검증 결과는 기대값이 아니다. 비교 기준은 원본 기대 결과뿐이고, Core 판정 기준은 바꾸지 않았다(docs/decisions.md DEC-004).

## 실행

- RunId: `20261214T103044Z-858d8f` (시작 2026-12-14T10:30:44.591179+00:00)
- 원본: `E1-fixture-v6.0`, manifest SHA-256 `94b5543317f76210e8542416c3ed39659ed6adf3239f5db6d9e9d9ca01be9b6b`
- 변환 규칙: `e01-convert/1`, 투영 규칙: `e01-public/1`
- Core 모델: `menagerie/universal_robots_ur5e@8161bba264d7fa7c99ca301e91e7fb44737676ad+sha256:ffd0a7b336d3`, 충돌 정책: `collision-policy/1`

## 요약

| 비교 상태 | 사례 수 |
| --- | --- |
| `MATCH` | 28 |
| `MISMATCH` | 8 |
| `EXCLUDED` | 0 |
| `INCOMPLETE` | 0 |
| 합계 | 36 |

## 원본 파일 SHA-256 전후 비교 (spec SC-003)

변환 실행 전후: 변화 없음 (파일 25개)
재검증 시점 재확인: 변화 없음 (확인한 파일 25/25개)

| 파일 | SHA-256 (변환 전) | 변환 후 |
| --- | --- | --- |
| `../robot-control-playground/experiment/E01/base-abc-recovery/02-formal/functional-registered.json` | `12d37badb2c02c27f517e4cae0f06d926f6b77dc72592424796a435a215d7772` | 같음 |
| `../robot-control-playground/experiment/E01/compound-formal-v4/performance/DEV/DEV-COMPOUND-complex.json` | `f7206327aeccba2ccececf24eb1ce03a20089b00a8aa7b7487a9efee569beada` | 같음 |
| `../robot-control-playground/experiment/E01/compound-formal-v4/performance/DEV/DEV-COMPOUND-simple.json` | `5bc6235735d2f6f7f6317ec3c94f93d72de763c806a9983d997f7672300a72c1` | 같음 |
| `../robot-control-playground/experiment/E01/compound-self-obstacle-independent-replacement/U0-U8-20261122-01/dataset-manifest.v6.lock.json` | `94b5543317f76210e8542416c3ed39659ed6adf3239f5db6d9e9d9ca01be9b6b` | 같음 |
| `../robot-control-playground/experiment/E01/compound-self-obstacle-independent-replacement/U0-U8-20261122-01/performance/DEV/DEV-COMPOUND-SELF-OBS-complex.json` | `74e103c6b03dd589f217651a330bd1a7271725e2b1acaa5c4716b6ea92d7f3e5` | 같음 |
| `../robot-control-playground/experiment/E01/compound-self-obstacle-independent-replacement/U0-U8-20261122-01/performance/DEV/DEV-COMPOUND-SELF-OBS-simple.json` | `658a6ad6831885a151eaac93d6cad8ff62ccb01a3ce82a7c032e4df7cc20780c` | 같음 |
| `../robot-control-playground/experiment/E01/data/functional-effective.json` | `c589c993910dc0b32b647f295711493ec662e004b5d1baea7e5280817b4a6c78` | 같음 |
| `../robot-control-playground/experiment/E01/data/performance/DEV/DEV-FREE-LONG-complex.json` | `911af0c0110ac59ab0544b13e74f3eb112ac65b2ff41e0e2fcfaf81eba136556` | 같음 |
| `../robot-control-playground/experiment/E01/data/performance/DEV/DEV-FREE-LONG-simple.json` | `24f15ba4b6a430d0b19c44416bc8bb4198652b2011a16c75159f9e78d2ccb577` | 같음 |
| `../robot-control-playground/experiment/E01/data/performance/DEV/DEV-FREE-SHORT-complex.json` | `f53a4fbd2c06a8869da5dad5de51810258c69bdb774e6ed71d16eb8b03b5f7aa` | 같음 |
| `../robot-control-playground/experiment/E01/data/performance/DEV/DEV-FREE-SHORT-simple.json` | `476abc069d6af950842b33bfbae2113091f1d2ac02468f70be4d72a1b9685f10` | 같음 |
| `../robot-control-playground/experiment/E01/data/performance/DEV/DEV-NARROW-complex.json` | `fae826ea26610c0ef262ba038521c2bf33c3a391e5f462763d0b3d654e41be78` | 같음 |
| `../robot-control-playground/experiment/E01/data/performance/DEV/DEV-NARROW-simple.json` | `4ebd7a2e517d5707a83ed637db7cbef02e30e7aa8b404ea1e98b08b767c5020e` | 같음 |
| `../robot-control-playground/experiment/E01/data/performance/DEV/DEV-OBS-BOX-complex.json` | `d8079764171b912e8e69f4a613d28ab862e1467b311296450fbd22744c431bfc` | 같음 |
| `../robot-control-playground/experiment/E01/data/performance/DEV/DEV-OBS-BOX-simple.json` | `6a118b6628a3f182b93465021b333e7de96b940efb3ed9de7649f783c63e0eb7` | 같음 |
| `../robot-control-playground/experiment/E01/data/performance/DEV/DEV-OBS-CYL-complex.json` | `862846ba4b82bcce1b36fd076a727e05adb8e77005b0644314ce30c455227a88` | 같음 |
| `../robot-control-playground/experiment/E01/data/performance/DEV/DEV-OBS-CYL-simple.json` | `7740351a6ee1001188f594fe7ed18e72ebe900ce40752b62dd539cd1f3751721` | 같음 |
| `../robot-control-playground/experiment/E01/data/performance/DEV/DEV-OBS-MULTI-complex.json` | `6709d47b3ca938d027cc8ff4c67036887b83280d97aa8ce859219041b9af7fa1` | 같음 |
| `../robot-control-playground/experiment/E01/data/performance/DEV/DEV-OBS-MULTI-simple.json` | `bf9551b86cd7d941581638456aee3f0d1be383f2297c8af0ffcf0177d77c0e78` | 같음 |
| `../robot-control-playground/experiment/E01/recovery/functional-added.json` | `c4c9b0839cbc0734f436a425217cd54daa0b4a86db56afb4ac46f75fbee98047` | 같음 |
| `../robot-control-playground/experiment/E01/recovery/performance/DEV/DEV-FLOOR-complex.json` | `031f6deb9d8aa2bf3ab3947443bbd968682322249fff015d82e91aab4222e039` | 같음 |
| `../robot-control-playground/experiment/E01/recovery/performance/DEV/DEV-FLOOR-simple.json` | `66dac4fecd396cf5a7abd7f836de8c44eb005d40ab23940a7f8adc0b2dcc8f09` | 같음 |
| `../robot-control-playground/experiment/E01/recovery/performance/DEV/DEV-SELF-complex.json` | `00a8724b433c2c6d17088b5ecd0233b1b0fdac488a4491dc201ada284a224337` | 같음 |
| `../robot-control-playground/experiment/E01/recovery/performance/DEV/DEV-SELF-simple.json` | `a42d46bbd53bf8cc1eab297093fb27a610600b049d9c45a85b41b1425bfa8def` | 같음 |
| `../robot-control-playground/experiment/E01/third-recovery/03-formal/functional-added.json` | `97f6f5cc2dc2d68b181b5f6e81b1371d4046e2750c228c45056acc8953b8ceaa` | 같음 |

## 불일치 (`MISMATCH`, 8개)

| 사례 | 사유 코드 | 사유 | 차이 |
| --- | --- | --- | --- |
| `DEV-NARROW-complex` | `ENDPOINT_INVALID_UNDER_CORE_MARGIN` | 시작·목표 상태가 Core 정책(margin 포함)으로 무효다. 원본 전제는 유효한 끝점이다 | goal: INVALID, min distance 0.0011747856184746352 m (pose_obstacle_2–wrist_3_link/0, obstacle), expected valid |
| `DEV-FLOOR-complex` | `ENDPOINT_INVALID_UNDER_CORE_MARGIN` | 시작·목표 상태가 Core 정책(margin 포함)으로 무효다. 원본 전제는 유효한 끝점이다 | start: INVALID, min distance 0.0017306032038662891 m (floor–wrist_3_link/0, floor), expected valid |
| `DEV-FLOOR-simple` | `ENDPOINT_INVALID_UNDER_CORE_MARGIN` | 시작·목표 상태가 Core 정책(margin 포함)으로 무효다. 원본 전제는 유효한 끝점이다 | start: INVALID, min distance 0.0014265243323231744 m (floor–wrist_2_link/1, floor), expected valid |
| `DEV-SELF-simple` | `ENDPOINT_INVALID_UNDER_CORE_MARGIN` | 시작·목표 상태가 Core 정책(margin 포함)으로 무효다. 원본 전제는 유효한 끝점이다 | start: INVALID, min distance 0.0014346707170149534 m (forearm_link/1–wrist_3_link/0, self), expected valid |
| `DEV-COMPOUND-SELF-OBS-complex` | `ENDPOINT_INVALID_UNDER_CORE_MARGIN` | 시작·목표 상태가 Core 정책(margin 포함)으로 무효다. 원본 전제는 유효한 끝점이다 | start: INVALID, min distance 0.001443359347194438 m (shoulder_link/0–wrist_1_link/0, self), expected valid; goal: INVALID, min distance 0.0004533733334292564 m (upper_arm_link/1–wrist_2_link/1, self), expected valid |
| `NEAR-CONTACT-SELF` | `POLICY_THRESHOLD_DIFFERS` | 원본 정책 문턱값과 Core margin이 달라 상태 판정이 다르다 | bracket[0]: INVALID, min distance 3.6615631013314776e-08 m (upper_arm_link/0–wrist_3_link/0, self); original valid (threshold 1e-05 m) |
| `NEAR-CONTACT-FLOOR` | `POLICY_THRESHOLD_DIFFERS` | 원본 정책 문턱값과 Core margin이 달라 상태 판정이 다르다 | bracket[0]: INVALID, min distance 1.809700663629732e-08 m (floor–wrist_2_link/1, floor); original valid (threshold 1e-05 m) |
| `NEAR-CONTACT-BASE` | `POLICY_THRESHOLD_DIFFERS` | 원본 정책 문턱값과 Core margin이 달라 상태 판정이 다르다 | bracket[0]: INVALID, min distance 7.21416260063279e-11 m (pose_base_proxy–wrist_1_link/0, base); original valid (threshold 1e-05 m) |

## 제외 (`EXCLUDED`, 0개)

없음

## 검증 미완료 (`INCOMPLETE`, 0개)

없음

## 용도 분류 (`MATCH`)

| 사례 | 종류 | 용도 |
| --- | --- | --- |
| `DEV-FREE-LONG-complex` | FREE-LONG | normal_state, normal_replay_candidate |
| `DEV-FREE-LONG-simple` | FREE-LONG | normal_state, normal_replay_candidate |
| `DEV-FREE-SHORT-complex` | FREE-SHORT | normal_state, normal_replay_candidate |
| `DEV-FREE-SHORT-simple` | FREE-SHORT | normal_state, normal_replay_candidate |
| `DEV-NARROW-simple` | NARROW | normal_state |
| `DEV-OBS-BOX-complex` | OBS-BOX | normal_state |
| `DEV-OBS-BOX-simple` | OBS-BOX | normal_state |
| `DEV-OBS-CYL-complex` | OBS-CYL | normal_state |
| `DEV-OBS-CYL-simple` | OBS-CYL | normal_state |
| `DEV-OBS-MULTI-complex` | OBS-MULTI | normal_state |
| `DEV-OBS-MULTI-simple` | OBS-MULTI | normal_state |
| `DEV-SELF-complex` | SELF | normal_state |
| `DEV-COMPOUND-simple` | COMPOUND-FLOOR-OBS | normal_state |
| `DEV-COMPOUND-complex` | COMPOUND-FLOOR-OBS | normal_state |
| `DEV-COMPOUND-SELF-OBS-simple` | COMPOUND-SELF-OBS | normal_state |
| `EDGE-HIT-OBS-simple` | EDGE-HIT-OBS | expected_collision |
| `EDGE-HIT-OBS-complex` | EDGE-HIT-OBS | expected_collision |
| `INVALID-START-bounds` | INVALID-START | error |
| `INVALID-GOAL-bounds` | INVALID-GOAL | error |
| `NEAR-CONTACT-OBS` | NEAR-CONTACT | near |
| `INVALID-START-collision` | INVALID-START | error |
| `INVALID-GOAL-collision` | INVALID-GOAL | error |
| `EDGE-HIT-SELF-recovery-1` | EDGE-HIT-SELF | expected_collision |
| `EDGE-HIT-SELF-recovery-2` | EDGE-HIT-SELF | expected_collision |
| `EDGE-HIT-FLOOR-recovery-1` | EDGE-HIT-FLOOR | expected_collision |
| `EDGE-HIT-FLOOR-recovery-2` | EDGE-HIT-FLOOR | expected_collision |
| `EDGE-HIT-BASE-1` | EDGE-HIT-BASE | expected_collision |
| `EDGE-HIT-BASE-2` | EDGE-HIT-BASE | expected_collision |
