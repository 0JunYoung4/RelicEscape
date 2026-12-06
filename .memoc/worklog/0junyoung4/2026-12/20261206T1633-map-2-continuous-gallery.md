---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-06T16:33:00
updated: 2026-12-06T16:33:00
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 단차 없는 ㄱ자 엄폐 회랑

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-06T16:33:00

## Summary

- 사용자가 그린 외곽을 기준으로 수평 윗면과 직각으로 꺾이는 안쪽 윤곽을 가진 석조물을 제작했다. `upper-cover` 하나에서 가로 돌출부 충돌을 계산하고, 이미지와 차폐 판정을 그 외곽에 맞췄다. [원화와 규격](../../../../assets/terrain/map2-joined-cover/README.md)
- 마지막 벽점프의 머리 위 공간을 위해 정상 발판의 밑면을 y2998에서 y3010으로 올렸다. 기존 엄폐벽과 출구 발판에 저장된 위치는 새 높이 y2850에서 복구한다.

## Verification

- 실제 게임 입력 1,257프레임으로 레일, 유물 복귀, 벽점프 10회와 ㄱ자 윗면의 도보 횡단을 거쳐 체력 100으로 정상 문에 도착했다. 재시작 시 정상 체크포인트를 복원했다.
- 원화의 알파 전체와 충돌 외곽이 일치한다. 상단과 하단 틈, 세로 몸체 및 돌출부에서 광선과 피해 판정 위치를 확인했다.
