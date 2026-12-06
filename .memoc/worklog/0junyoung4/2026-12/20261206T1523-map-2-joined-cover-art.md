---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-06T15:23:11
updated: 2026-12-06T15:23:11
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 기존 레일과 ㄱ자 엄폐 회랑

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-06T15:23:11

## Summary

- 기존 공용 청색 레일 이미지와 렌더러를 맵 2 대각선 경로에 적용했다. 소켓과 유물 운반부를 기존 위치에서 사용한다.
- 왼쪽 엄폐벽과 위쪽 오른쪽 출구 회랑을 깊은 석재 받침으로 연결한 한 장의 이미지로 그린다. 두 충돌체와 레이저 차폐 계산은 기존 영역을 사용한다. [이미지와 배치 규격](../../../../assets/terrain/map2-joined-cover/README.md)

## Verification

- 양방향 레일 운반, 엄폐벽 꼭대기와 회랑 착지, 정상 문 도달, 상하 레이저 개구부의 노출과 차폐를 확인했다. 일반 화면에서 같은 카메라의 수정 전후를 비교했다.
