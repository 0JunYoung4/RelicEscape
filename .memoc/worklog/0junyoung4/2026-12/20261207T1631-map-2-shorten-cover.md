---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-07T16:31:00
updated: 2026-12-07T16:31:00
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 ㄱ자 엄폐 블록 밑면 조정

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-07T16:31:00

## Summary

- ㄱ자 엄폐의 아래쪽을 돌 줄눈까지 46월드 단위 줄였다. 세로 원화는 윗면을 기준으로 자르므로 돌 줄눈과 가로 돌출부의 크기가 유지된다.
- 레이저가 아래쪽 틈에서 폭 전체를 통과하는 높이는 y2180까지 올라갔다. [회랑 규격](../../../../assets/terrain/map2-joined-cover/README.md)

## Verification

- 기존 입력으로 벽점프 10회와 정상 문 체력 100 도달을 재현했다. 발사가 끝난 뒤 서로 다른 여섯 타이밍에서 출발해 같은 경로를 완료했다.
- 새로 열린 아래 틈에서는 발사 피해가 발생하고, 그 위에 남은 엄폐 구역에서는 피해가 없는 것을 확인했다.
