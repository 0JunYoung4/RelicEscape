---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-07T16:27:00
updated: 2026-12-07T16:27:00
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 상단 레이저 동시 발사

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-07T16:27:00

## Summary

- 오른쪽 벽에 아홉 렌즈가 달린 대형 고정형 발사기를 적용했다. 3.6초 휴지와 0.8초 예고를 거쳐 0.6초 동안 기존 레이저의 노출 범위 전체가 동시에 작동한다. [장치 이미지와 규격](../../../../assets/terrain/map2-machinery/README.md)
- 예고와 발사에 같은 범위를 사용한다. 세로벽, 가로 돌출부, 위아래 틈의 광선 끝을 실제 피해 범위에 맞췄다.

## Verification

- 예고 및 엄폐 뒤에서 피해가 없고, 노출된 위아래 틈과 오른쪽 구간에서 발사당 피해가 25인 것을 확인했다.
- 석궁부터 정상까지 실제 SDL 입력 재생으로 도달했고, 중간 낙하 및 정상 재시작 때 복귀 상태를 확인했다.
