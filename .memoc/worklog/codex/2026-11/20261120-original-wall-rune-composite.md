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
# 기존 암벽 원본 보존 문양 합성

- 사용자 요청: 기존 벽 이미지를 유지하며 문양 벽을 합치고 처음부터 다시 그리지 않는다.
- 내장 image_gen으로 국소 편집 후 원본 픽셀을 복원하여 우측 영역만 합성했다. `opening-cave-backdrop-rune-v2.png`와 제작 프롬프트를 저장했다. 원본과 기존 시안은 보존했다.
- 변경 bbox (1931,131,2171,678). 편집 영역 밖 세 구역의 ImageChops 차이가 없음을 확인했다. 2172×724 PNG, 축소 미리보기로 문양 전체를 시각 확인했다.
- 게임 코드에는 적용하지 않았다.
