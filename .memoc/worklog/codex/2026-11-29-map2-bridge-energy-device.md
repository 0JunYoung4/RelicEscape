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
# 맵 2 다리 중앙 장치 단독 시안

- 그림자 장벽의 상하 고정부 배치를 참고하고, 기존 석교의 육각 각인 석재와 푸른 에너지로 [장치 단독 이미지](../../../assets/concepts/map2-fortress-bridge-v1/energy-device-v1.png)를 제작했다.
- 가동 상태 한 장으로 저장했으며 이미지 외곽의 실제 투명도를 확인했다. 원본 생성 지시문은 [석교 시안 문서](../../../assets/concepts/map2-fortress-bridge-v1/README.md)에서 찾을 수 있다.
- 사용자 요청에 따라 [v2 고정부](../../../assets/concepts/map2-fortress-bridge-v1/energy-mounts-v2.png)의 끝을 안쪽으로 굽혀 마주 보게 했다. 상하 석재만 보이도록 가운데의 에너지와 발광을 제거했다.
- [v3 고정부](../../../assets/concepts/map2-fortress-bridge-v1/energy-mounts-v3.png)는 석교 판석의 짙은 청회색, 절제된 마모 표현과 녹회색 각인에 맞췄다. 상하 배치와 가운데 투명 영역을 확인했다.
- [v4 고정부](../../../assets/concepts/map2-fortress-bridge-v1/energy-mounts-v4.png)는 같은 스프라이트의 상하 반전으로 두 부품의 모양과 크기를 맞췄다. 픽셀 대칭과 중앙의 투명도를 확인했다.
- [v5 장치](../../../assets/concepts/map2-fortress-bridge-v1/energy-device-v5.png)는 아래에서 위로 솟아 폭이 불규칙하게 바뀌는 광선을 v4 고정부 뒤에 합성했다. 광선의 연결과 투명 여백을 확인했으며 광선 레이어를 따로 보관했다.
- [v6 광선](../../../assets/concepts/map2-fortress-bridge-v1/energy-stream-v6-loop.webp)은 짙은 남색 중심을 유지하고 가장자리 결이 위로 흐르는 24프레임 1.20초 루프다. 고정부와 독립된 투명 시트와 WebP를 제작하고 프레임 순서, 연결부, 상승 방향을 확인했다.
- [v7 광선](../../../assets/concepts/map2-fortress-bridge-v1/energy-stream-v7-loop.webp)은 분출점의 번짐과 좌우 일렁임을 줄였다. 중심의 좌우 변위는 v6의 40%로 낮추고 푸른 결의 상승과 24프레임 규격을 유지했다.
- [v8 광선](../../../assets/concepts/map2-fortress-bridge-v1/energy-stream-v8-loop.webp)은 독립 스프라이트로 광선 내부에 상승 흐름을 넣었다. 상단은 둥글게 눌린 끝으로 바꾸고 내부 결이 닿는 시점에 짧은 압력 파동을 옆으로 퍼뜨린다.
- [v9 두 시안](../../../assets/concepts/map2-fortress-bridge-v1/energy-stream-v9-comparison.webp)은 같은 원화의 세로 결을 위로 움직여 광선 안팎의 질감을 맞췄다. 청회색 시안과 RGB 하나를 쓰는 단색 시안을 각각 투명한 24프레임으로 저장했다.
- 검푸른 단색 v9를 v4 석재 고정부와 함께 다리 중앙에 배치했다. [전체 파노라마](../../../assets/concepts/map2-fortress-bridge-v1/bridge-mono-panorama.png)와 [장치 확대 루프](../../../assets/concepts/map2-fortress-bridge-v1/bridge-mono-detail.webp)에서 확인할 수 있다.
