---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-04T11:22:10
updated: 2026-12-04T11:22:10
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 석재 발판과 벽점프 동선

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-04T11:22:10

## Summary

- 발판을 성채 청회색 석재 한 장으로 제작했다. 윗면과 수직 옆면은 충돌에 맞추고, 아랫면 세 종류를 넣었다.
- 첫 착지대 옆면 벽점프와 하단 180월드 단위 간격을 맞췄다. 이전 저장의 옮겨진 위치는 대응하는 발판의 새 윗면으로 복원한다.

## Changed Files

- `assets/terrain/map2-stone-platforms-v3/`
- `data/sections/map2-ascent.json`
- `map2_ascent.py`, `map2_ascent_art.py`, `map2_layout.py`, `save_state.py`
- `docs/map2-blockout-implementation.md`, `tools/verify_map2_ascent.py`

## Verification

- SDL 게임 루프에서 첫 착지대 옆면 `x=850` 벽점프→`y=524` 착지, 레일과 유물 복귀, 레이저 엄폐 후 정상 문까지 체력 손실 없이 도착.
- 맵 2·화면·사전 로딩·저장 관련 테스트 78개 통과. 기존 저장 위치 표본 1,627개에서 유효한 발 디딤 위치 복원.

## Follow-up

_None._

## Related

- [Activity](../../../activity.md)
- [Worklog](../../README.md)
- [Actor](../../../actors/0junyoung4.md)
