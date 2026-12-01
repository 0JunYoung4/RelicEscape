---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-01T07:45:49
updated: 2026-12-01T07:45:49
status: active
tags:
  - memoc
  - memoc/worklog
---
# 전투방 발판 높이와 골렘 배치

- 요청: 전체 발판을 낮추고 골렘을 맨 위 발판 양끝에 배치.
- 세 발판을120만큼 내림. 상면은248/448/248, 중앙과 양옆의200 높이차 유지.
- 골렘은 위 발판 양끝에서 몸체가 지지되는 위치에 생성, 안쪽을 보며 각 절반 순찰.
- 이미지 시안v4는 미적용; 기존 런타임 이미지 사용.
- 검증: test_combat_room 9개, test_crystal_golem 8개 통과. 점프 이동·착지,60초 순찰 범위 포함.
- SDL 검수: docs/combat-lowered-combat.png.
