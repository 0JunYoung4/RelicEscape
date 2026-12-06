---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-06T14:52:12
updated: 2026-12-06T14:52:12
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 차폐문과 벽 두께 조정

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-06T14:52:12

## Summary

- 차폐문·천장·바깥 막음벽은 상면 y2083을 유지하고 아래로 72월드까지 늘렸다. 내부 통로 폭과 정상 문 개구부를 보존하면서 석재 노출 폭을 120으로 넓혔다.
- 상단 엄폐벽은 발사대 쪽으로, 하단 엄폐벽은 왼쪽으로 확장했다. 덮인 하단 저장 위치를 원래 발판의 안전한 면으로 복원한다. [벽면 파츠 규격](../../../../assets/terrain/map2-wall-masonry/README.md)

## Verification

- 하차대 가장자리에서 걷기 속도 짧은 점프로 접근 발판에 착지했다. SDL 실제 입력에서 레일, 유물 복귀, 벽점프 10회, 재시작 후 열린 문과 체크포인트, 정상 문 도달 체력 100을 확인했다.
- 레이저 발사 중 넓어진 차폐벽 앞에서 빔이 끊기고, 벽 뒤는 피해가 없으며 상하 개구부는 피해가 발생했다. 예전 합법적 저장 표본 3,232개를 확인했다.
