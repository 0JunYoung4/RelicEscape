---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-04T10:54:18
updated: 2026-12-04T10:54:18
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 석궁 입구와 첫 착지대 통석 발판

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-04T10:54:18

## Summary

- 두 발판의 전체 윤곽에 맞춘 상판과 역삼각형 뒷받침을 제작했다. 아래로 좁아지는 받침 양옆으로 후경이 보인다.

## Changed Files

- `README.md`
- `assets/terrain/map2-entry-terrain-v1/README.md`
- `map2_ascent.py`
- `map2_ascent_art.py`
- `tests/test_map2_ascent.py`
- `tests/test_map2_ascent_art.py`
- `assets/terrain/map2-entry-platforms-v2/`
- `docs/map2-entry-platforms-comparison.webp`
- `docs/map2-blockout-implementation.md`

## Verification

- SDL 게임 입력 재생 262프레임의 동작 비교, 받침 여백과 조준점 확인, 첫 착지대 `y=378` 검수.
- 맵 2·화면·사전 로딩 관련 테스트 43개 통과.

## Follow-up

_None._

## Related

- [Activity](../../../activity.md)
- [Worklog](../../README.md)
- [Actor](../../../actors/0junyoung4.md)
