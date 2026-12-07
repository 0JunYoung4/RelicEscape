---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-07T17:12:00
updated: 2026-12-07T17:12:00
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 상승로 외벽 석재와 암부 통합

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-07T17:12:00

## Summary

- 밝은 석재부터 불규칙한 돌단과 암부까지 하나의 외벽 원화로 제작했다. 오른쪽 벽은 원화를 가로로 반전하고 세로 반복 위치를 어긋나게 배치한다. [외벽 이미지와 참고 자료](../../../../assets/terrain/map2-wall-masonry/README.md)
- 넓은 카메라에서 필요한 바깥 부분은 같은 원화의 가장 어두운 끝을 연장한다. 출입구와 벽점프 충돌 위치는 기존 지형에서 가져온다.

## Verification

- 하단, 중단과 정상 출입구를 실제 게임 화면에서 비교했다. 카메라를 움직여도 벽체에 빈 픽셀이 생기지 않았고, 통로와 출입구의 안쪽 영역은 유지됐다.
- 벽점프와 레이저가 포함된 전체 동선을 재생해 정상 문에 체력 100으로 도착했다. 관련 테스트 94개가 통과했다.
