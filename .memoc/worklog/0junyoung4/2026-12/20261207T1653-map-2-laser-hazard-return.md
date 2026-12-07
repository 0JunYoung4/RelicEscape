---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-07T16:53:00
updated: 2026-12-07T16:53:00
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 레이저 피격 암전 복귀

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-07T16:53:00

## Summary

- 맵 2 레이저의 피해량을 20으로 바꿔 체력 표시 두 칸을 깎는다. 가시의 피격과 암전 복귀 상태를 공용으로 사용한다.
- 접근 발판, 하차대, 이전 안전 위치 및 활성 체크포인트 중 가장 가까운 착지 가능한 위치로 복귀한다. 피격 후 암전 중 저장은 예정된 안전한 복귀 위치를 기록한다. [상승로 진행 규칙](../../../../docs/map2-upper-revision.md)

## Verification

- SDL 실제 화면에서 체력 10칸이 8칸으로 줄고 완전히 어두워진 뒤 이동하는 것을 확인했다. 정상 체크포인트가 없는 경우와 있는 경우 모두 해당 안전 위치에서 화면이 다시 밝아진다.
- 차폐문과 체크포인트 진행을 유지하며, 암전 도중 종료해도 복귀 위치와 남은 체력을 저장한다.
