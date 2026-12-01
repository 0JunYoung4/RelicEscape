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
# 문틀 장식 제외와 자연스러운 바닥·천장

- 사용자 요청1: 문틀 끝에 따로 붙인 덩굴이 어색하니 제외. 해당 draw_corner 호출만 제거했고 나머지 모서리 장식 유지.
- 사용자 요청2: 자갈·이끼가 있는 바닥과 천장을 반드시 직선으로 맞추지 말 것. 기존 승인 PNG를 바꾸지 않고 정적 텍스처 메시로 작은 높낮이를 표현.
- draw_surface는24월드 간격으로 바닥 약0~10.5 높낮이, 천장은 반대 방향1.8배로 이어 그린다. 월드 위치 기준으로 타일 접합에 높이 차가 생기지 않게 한다. 덮개 표면도 닫히면 주위 바닥과 같은 위상.
- 충돌과 캐릭터 움직임은 기존 유지. 시작 동굴과 최초 착지방도 그대로. 검은 바위 속 채움으로 SDL 메시의 가는 경계 틈을 가렸다.
- 관련28개(22.288초), 최종 렌더4개(2.319초), 컴파일·diff 통과. docs/organic-terrain-entry.png·combat.png·gallery.png 및 최신 전체 맵 실제 SDL 확인.
