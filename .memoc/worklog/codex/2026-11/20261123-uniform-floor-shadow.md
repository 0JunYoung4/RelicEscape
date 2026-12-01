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
# 덮개와 바닥의 그림자 통일

- 요청: 열리는 바위 전체를 보여주지 말고 주변 바닥처럼 자연스럽게 가림.
- 별도 사선/삼각형 rim_only 그림자 제거. 고정 턱과 덮개를 먼저 그린 뒤 공통 바닥 암전을0~-56에 적용하고 그 밑은 검게 가렸다.
- 마지막에 열린 통로만 클리핑해 다시 그려 접근 조명과 빈 구멍을 유지한다. 두께112/충돌/우측 개방은 유지. 새 이미지 생성 없음.
- 관련28개 테스트(20.208초) 통과. docs/combat-shaft-v6-{closed,half-open,open,open-dark,open-near,landing}.png와 approach.gif 및 최신 전체 방 화면 SDL 검토.
