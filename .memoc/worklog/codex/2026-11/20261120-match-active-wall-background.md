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
# 현재 적용 벽과 통합 배경 맞춤

- 현재 적용 파일 `opening-cave-backdrop-v2.png`를 기준으로 원본 픽셀과 실제 런타임 배율/밝기를 비교했다. PNG와 게임 모습의 차이는 추가 어둡기와 확대에 있었다.
- 기존 문양 벽의 영역에 맞춘 합성 배경 v3를 제작·적용하고 별도 문양 로드/렌더를 제거했다. 이동 경계와 물리/카메라/색상 배율은 유지했다.
- 자산 변경 bbox (2088,305,2172,571). SDL 비교로 입구·중앙 전체와 끝 화면 x842 이전 영역의 픽셀 동일성을 확인했다.
- 동굴 테스트 4개 통과, 세 위치 렌더 및 점프 공간 확인. 새 생성 없이 기존 이미지의 국소 합성만 조정했다.
