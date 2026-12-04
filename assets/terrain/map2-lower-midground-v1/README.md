# 맵 2 하단의 무너진 유적 중경

석궁 입구에서 레일 도크까지 부서진 석재를 발판 뒤에 배치한다. 넓은 중앙 공간으로 석궁의 유물 궤적이 보이고, 모서리에 남은 기둥과 아치가 대각선 동선 주변의 깊이를 만든다.

| 게임용 이미지 | 크기 | 원화 |
| --- | --- | --- |
| `broken-arch.png` | 642×1024 | [한쪽 기둥과 곡선이 남은 아치](broken-arch-source.png) |
| `broken-pillar.png` | 328×1024 | [비스듬히 부러진 기둥](broken-pillar-source.png) |
| `collapsed-arch.png` | 1024×693 | [가운데가 무너진 아치](collapsed-arch-source.png) |

내장 ImageGen에 RelicEscape의 [성채 후경](../map2-ascent-background-v1/background-source.png)과 [A 입구홀 화면](../../../docs/map2-a-entrance-hall.png)을 입력해 청회색 석재와 푸른 주변광을 이어 갔다. `HK-CT-05`에서는 발판 뒤의 큰 아치, `SS-CC-04`에서는 안개 속 구조물마다 대비를 다르게 주는 방식을 참고했다. 게임용 파일은 원화 주변의 투명 여백을 잘라 원래 종횡비로 축소했다. [생성 지시문](imagegen-prompts.txt)

다섯 곳의 조각은 발판과 벽 뒤에서 카메라를 따라 시차 0.60으로 움직인다. 자산마다 배치 위치와 폭·색·불투명도를 지정한다. [인게임 화면과 검수](../../../docs/map2-blockout-implementation.md#석궁-입구부터-레일-도크까지의-중경)
