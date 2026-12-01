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
# 문양 내부 세부 균열

- 내장 image_gen으로 문양 내부의 가늘고 불규칙한 가지 균열을 제작하고 v6 통합 배경으로 적용했다.
- 기존 외곽 접합과 밝은 문양/푸른 균열 픽셀을 보존하고 내부 영역에만 합성했다. 변경 bbox (2063,372,2146,526).
- 원본 보존 비교 및 동굴 테스트 4개 통과, SDL 세 위치 렌더 확인. 카메라·밝기·충돌은 유지했다.
