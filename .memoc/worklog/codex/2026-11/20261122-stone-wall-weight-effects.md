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
# 돌벽 먼지와 화면 진동

- 요청: 올라오고 내려가는 돌벽에 먼지와 가벼운 화면 흔들림으로 무게감 추가.
- StoneWallEffects는 바닥 틈의 양옆 먼지를 시작/정지 때 분출하고 움직인 거리에 비례해 연속 방출한다. 회녹색 반투명 방사형 SDL 삼각형으로 퍼지고0.7~1.1초에 사라진다. 블렌드 상태 복원.
- 이동 중 약한 진동, 시작1.8px/정지3.2px 감쇠 진동. HUD 이전 카메라 원점을 복원해 누적 이동과 충돌·UI 영향을 피한다. 체력 회복 중에도 효과 시간 진행, 방 이동/재시작 때 초기화.
- 효과4개·전투방22개 테스트 통과. 실제 SDL 상승→정지→하강→소멸 GIF와 먼지 PNG 확인. 미리보기: docs/combat-stone-wall-weight.gif.
- 최종 전체159개 테스트(62.930초), 컴파일, diff 검사 통과.
