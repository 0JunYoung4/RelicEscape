---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-04T11:58:42
updated: 2026-12-04T11:58:42
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 석궁 입구와 레일 도크 사이의 중경

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-04T11:58:42

## Summary

- 무너진 기둥과 아치 이미지 3장을 5곳에 배치했다. 후경과 발판 사이에 시차 0.60으로 렌더링하며 석궁 조준선과 하단 발판 사이의 여백을 확보했다.

## Changed Files

- `README.md`
- `data/sections/map2-ascent.json`
- `docs/map2-blockout-implementation.md`
- `map2_ascent.py`
- `map2_ascent_art.py`
- `map2_layout.py`
- `tests/test_map2_ascent.py`
- `tests/test_map2_ascent_art.py`
- `tests/test_map2_layout.py`
- `assets/terrain/map2-lower-midground-v1/`
- `docs/map2-lower-midground-gameplay.webp`

## Verification

- SDL 입력 1,337프레임과 충돌체 21개, 석궁 조준점과 레일 표시 픽셀 비교가 일치했다.
- 960×540에서 카메라 세로 이동 160월드 단위당 중경 48픽셀 이동을 확인했다. 맵 2·화면·사전 로딩 관련 테스트 54개 통과.

## Follow-up

_None._

## Related

- [Activity](../../../activity.md)
- [Worklog](../../README.md)
- [Actor](../../../actors/0junyoung4.md)
