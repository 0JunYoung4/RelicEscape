---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-07T16:36:00
updated: 2026-12-07T16:36:00
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 레이저 벽면 차단

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-07T16:36:00

## Summary

- 발사 범위의 높이마다 발사구 쪽 첫 실제 충돌 면을 찾아 예고와 피해 범위를 함께 자른다. 여닫는 차폐문 상태에 맞춰 충돌 지형을 사용한다.
- 발사 중 충돌 면의 노출된 쪽에 접촉광과 불티를 표시한다. [상단 레이저](../../../../assets/terrain/map2-machinery/README.md)

## Verification

- 실제 SDL 화면에서 ㄱ자의 세로벽, 돌출부와 통로 왼쪽 벽에 광선이 멈추는 위치와 접촉광을 확인했다.
- 가까운 벽과 먼 벽이 겹치거나 발사구 일부가 막힌 경우를 테스트했다. 전체 동선 입력 재생에서 정상 문에 체력 100으로 도착했고, 재시작 시 체크포인트를 복원했다.
