# Contract: 장면 정의 파일 (YAML)

필드와 검증 규칙은 [data-model.md](../data-model.md) §장면이 정본이다. 이 문서는 파일 형식과 예시만 보인다.

## 파일 규칙

- 인코딩 UTF-8, 확장자 `.yaml`. 위치는 `configs/scenes/`(시험용은 `tests/fixtures/scenes/`).
- 최상위 키는 `name`, `base_proxy`, `obstacles`, `initial_joint_positions`만 허용한다. 알 수 없는 키, 중복 키, 타입 불일치는 `INVALID_SCENE`이다.
- 길이·좌표 단위는 m, 각도는 rad이다(내부 단위, `docs/architecture.md §구성요소 간 약속` 단위·정밀도·프레임).

## 예시: 기본 장면 (`configs/scenes/default.yaml`)

```yaml
name: default
base_proxy: pose_base_proxy
```

## 예시: 정적 장애물 장면

```yaml
name: three-obstacles
base_proxy: pose_base_proxy
initial_joint_positions: [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
obstacles:
  - name: table
    shape: box
    position: [0.5, 0.0, 0.2]
    orientation: [1.0, 0.0, 0.0, 0.0]
    size: [0.2, 0.3, 0.2]
  - name: post
    shape: cylinder
    position: [-0.4, 0.3, 0.3]
    orientation: [1.0, 0.0, 0.0, 0.0]
    size: [0.04, 0.3]
  - name: ball
    shape: sphere
    position: [0.0, -0.5, 0.6]
    orientation: [1.0, 0.0, 0.0, 0.0]
    size: [0.05]
```

## 장면 ID 정규화

장면 ID 해시는 다음을 JSON(키 정렬, 공백 없음, 실수는 Python `repr`)으로 만든 바이트의 sha256이다:
`{"model_id": ..., "name": ..., "base_proxy": ..., "initial_joint_positions": ... 또는 null, "obstacles": [...]}`.
장애물 순서는 파일 순서를 유지한다(순서가 다르면 다른 장면이다).
