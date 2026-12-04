---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-04T10:34:23
updated: 2026-12-04T10:34:23
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 성채 상승로 후경 적용

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-04T10:34:23

## Summary

- ImageGen 세로 원화를 하단·중단·상단으로 잘라 후경으로 적용했다. 세 장은 시차 0.25와 공통 기준점을 사용하며 본편 사전 로딩에서 준비한다.

## Changed Files

- `assets/terrain/map2-ascent-background-v1/`
- `map2_ascent_art.py`, `map2_ascent.py`, `opening_cave.py`, `lower_caves.py`, `main.py`
- `docs/map2-blockout-implementation.md`, `docs/map2-ascent-background-gameplay.webp`

## Verification

- 세 조각을 합쳐 원화와 픽셀 일치. SDL 본편 입력 재생에서 A 입구홀→석궁→첫 발판→정상 문, 두 접합부 확인.
- 화면 비율 3종·SDL 화면 165개에서 원경의 미도색 픽셀 없음. 관련 테스트 44개 중 43개 통과, 1개 오류는 변경 전과 동일.

## Follow-up

_None._

## Related

- [Activity](../../../activity.md)
- [Worklog](../../README.md)
- [Actor](../../../actors/0junyoung4.md)
