---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-04T10:46:39
updated: 2026-12-04T10:46:39
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 석궁 입구 벽과 발판 텍스처

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-04T10:46:39

## Summary

- 석궁 입구와 첫 착지대에 어두운 청회색 상판·받침·벽을 적용했다. 상판은 충돌 경계를 사용하고 벽 노출 면은 위쪽 블록아웃으로 옅어진다.

## Changed Files

- `lower_caves.py`
- `main.py`
- `map2_ascent.py`
- `map2_ascent_art.py`
- `opening_cave.py`
- `tests/test_map2_ascent.py`
- `tests/test_map2_ascent_art.py`
- `tests/test_map2_integration.py`
- `tests/test_region_preload.py`
- `assets/terrain/map2-entry-terrain-v1/`
- `docs/map2-entry-terrain-gameplay.webp`
- `docs/map2-blockout-implementation.md`

## Verification

- SDL 입구부터 첫 착지까지 적용 전후 262프레임의 충돌·동작 일치. 순간이동 및 점프 재착지의 발 위치 `y=378` 확인.
- 맵 2·사전 로딩·화면 관련 테스트 43개 통과.

## Follow-up

_None._

## Related

- [Activity](../../../activity.md)
- [Worklog](../../README.md)
- [Actor](../../../actors/0junyoung4.md)
