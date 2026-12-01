---
memoc: true
type: worklog
actor: codex
date: 2026-11-20
scope: project-memory
updated: 2026-12-01T07:45:49
created: 2026-12-01T07:45:49
status: active
tags:
  - memoc
  - memoc/worklog
---
# 안쪽으로 넓어지는 동굴과 문양 벽 단순화

- 사용자 요청으로 천장 간격을 입구 440→문양 쪽 740으로 바꿨다. x600~4600을 완만한 곡선으로 연결하고 40 단위 구간으로 그림/충돌을 맞췄다.
- 종유석도 곡선을 따라가며 입구에서는 짧게 한다. 카메라·배경 밝기·바닥은 유지했다.
- 내장 image_gen으로 `opening-cave-rune-wall-v1.png`(724×2172 RGBA)와 프롬프트를 저장했다. 타이틀 문양의 큰 형태를 유지한 굵은 도트이며 원본은 보존했다.
- 동굴 테스트 4개 통과. SDL 세 위치 렌더 확인, 최대 점프 머리 y762.5가 입구 천장 y860 아래임을 확인했다.
