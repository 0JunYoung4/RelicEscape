---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-01T07:47:04
updated: 2026-12-01T07:47:04
status: active
tags:
  - memoc
  - memoc/worklog
---
# Health orb HUD and damage balance

actor: codex
actor_source: MEMOC_ACTOR
branch: main
status: done
created: 2026-12-01T07:47:04

## Summary

- 삼등분 유물 구와 체력 10칸을 본편에 연결했다. 일반 몬스터는 1칸, B1 집게·점프·포효 낙석은 2칸을 차감한다. 저장 체력 단위는 100점을 유지한다.

## Changed Files

- 체력 HUD와 유물 연동은 `health.py`, `main.py`, `lower_caves.py`에 있다.
- 피해량은 `data/gameplay.json`, 스프라이트는 `assets/ui/health-orb-v1/hud-atlas.png`에 있다.

## Verification

- SDL 전투방 캡처에서 만피 10칸, 일반 피격 9칸, 보스 피격 8칸의 중앙 픽셀을 확인했다.
- 체력·피해 관련 테스트 26개가 통과했다. 전체 테스트에서 확인한 인트로·유물 문제 5개는 변경 전 커밋 `21122ce`에서도 재현됐다. 맵 2 관련 테스트 21개는 별도 재실행에서 통과했다.

## Follow-up

_None._

## Related

- [Activity](../../../activity.md)
- [Worklog](../../README.md)
- [Actor](../../../actors/codex.md)
