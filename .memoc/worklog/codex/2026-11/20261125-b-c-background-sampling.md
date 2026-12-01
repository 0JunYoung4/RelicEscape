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
# B–C 원경 확대 보정

- 기존 원경에만 선형 텍스처 필터를 적용했다. 가시층 아래 배경은 원본 하단 243px를 사용해 위쪽 원경과 세로 픽셀 밀도를 맞췄다.
- 1080p SDL 렌더에서 가시층 위·아래와 C 진입부를 비교했다. 하단 경로 테스트 17개가 통과했다.
