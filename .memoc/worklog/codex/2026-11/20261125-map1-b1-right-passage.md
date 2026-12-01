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
# B1 오른쪽 진입 통로와 전경 그림자

- 초기 배치도의 C→B1 진입은 방 오른쪽이다. 둥지 v2의 원경·지형·전경을 각각 확인한 결과, 해당 위치는 덩굴에 가려 보였고 별도 통로 지형도 빠져 있었다. C의 실행 코드에는 봉인문이 있다.
- `assets/concepts/b1-hermit-crab/right-passage-v1/`에 새 통로 천장, 바닥을 이은 지형, 원경, 검은 그림자 전경을 저장했다. 2,410 × 790 전체 시안과 960 × 540 오른쪽 확대에서 통로 아래 보행 공간을 확인했다.
- Team Cherry의 Forgotten Crossroads·Green Path 비교와 King’s Pass 시연을 참고했다. 적용한 내용은 짧고 낮게 눌린 입구, 방까지 이어지는 바닥, 시야를 열어 두는 그림자 전경이다.
- 플레이어가 방 쪽으로 통로를 완전히 지나고 나서 기존 전투방 바위 봉인문이 내려오는 연출을 추가했다. 봉인문 PNG와 진입·봉쇄 GIF를 같은 폴더에 저장했다.
- 최신 `camera-entry-fight-preview.gif`는 진입 중 960 × 540 구도를 사용하고, 중앙에서 전투가 시작되면 약 0.54초 동안 폭을 1,392까지 넓힌다. 카메라 전환과 석문 하강은 같은 전투 시작 시점에서 출발한다.
- `camera-entry-fight-preview-v2.gif`에서 첫 대면 자세를 등딱지에 몸을 숨긴 모습으로 바꿨다. 기존 카메라·석문 타이밍과 보스 바깥 영역의 프레임을 검증했다.
