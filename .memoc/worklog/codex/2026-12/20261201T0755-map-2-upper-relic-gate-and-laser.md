---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-01T07:55:27
updated: 2026-12-01T07:55:27
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 상단 유물 복귀와 레이저 엄폐

actor: codex
actor_source: MEMOC_ACTOR
branch: main
status: done
created: 2026-12-01T07:55:27

## Summary

- 레일 하차대와 장치실로 유물 복귀 퍼즐을 구성했다. 지정 유물로 복귀한 문 개방만 저장하며, 미완료 복구는 하차대로 돌아간다.
- 상단 계단을 2.0H 간격의 벽점프로 교체했다. 상단 레이저의 그림과 피해는 같은 차폐 사각형을 사용한다.

## Changed Files

- `data/sections/map2-ascent.json`, `map2_layout.py`, `map2_ascent.py`
- `main.py`, `save_state.py`, `tools/verify_map2_ascent.py`, 맵 2 테스트와 문서

## Verification

- `--map2-blockout` 경로에 입력을 재생해 1,319프레임에 정상 문에 도달했다. Shift 없이 벽점프 10회, 상단 낙하, 문 저장·사망 후 복구, 레일 왕복, 빔 차폐를 확인했다.
- 맵 2, 저장, 화면 관련 테스트 59개를 통과했다. 수동 전체화면과 실기기 성능은 미확인이다.

## Follow-up

_None._

## Related

- [Activity](../../../activity.md)
- [Worklog](../../README.md)
- [실행과 검증](../../../../docs/map2-blockout-implementation.md#레일-이후-개정)
