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
# B1 왼쪽 집게 내려찍기 시안

- v4 조립 자세를 내장 ImageGen으로 몸체와 좌우 집게의 세 투명 PNG로 다시 분리했다. `parts-v4.json`의 좌표는 PNG 왼쪽 위 기준이며 집게 상대 배율을 함께 저장했다.
- [GIF](../../../../assets/concepts/b1-hermit-crab/claw-slam-preview-v4.gif)는 화면 왼쪽 집게 들기·멈춤·내려찍기·회수의 2초 반복이다. 오른쪽 집게는 몸체에 붙은 준비 자세를 유지한다. 실제 동굴 배경으로 렌더해 타격 프레임에서 집게 끝과 바닥의 접촉을 확인했다.
- `claw-slam-keyframes-v4.png`는 네 자세와 파츠 비교용이다. 사용자 요청 범위는 이미지 시안까지다.
