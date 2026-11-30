# 첫 추락 착지방 독립 레이어

첫 동굴의 문양벽 앞에서 붕괴·추락한 뒤 일어나는 `landing` 방용 자산이다. 전투방 아래 A 착지대와는 별도 공간이다.

| 자산 | 역할 | 생성 프롬프트 |
| --- | --- | --- |
| [far-chamber.png](far-chamber.png) | 낮은 대비의 먼 암벽·대형 아치, 불투명 원경 | [프롬프트](far-chamber.prompt.txt) |
| [midground-ruins.png](midground-ruins.png) | 중간 거리의 폐기둥·깨진 아치, 투명 PNG | [프롬프트](midground-ruins.prompt.txt) |
| [play-terrain.png](play-terrain.png) | 원본의 좁은 수직 통로·보행면·바닥 단면·출구 프레임, 뒤 벽을 비운 투명 PNG | [프롬프트](play-terrain.prompt.txt) |

내장 image_gen으로 각각 제작했다. HK-CT-05에서 먼 아치·중간 기둥·선명한 플레이 지형의 구분을 참고했고, 플레이 지형은 프로젝트의 기존 `opening-fall-shaft-v4.png`를 편집 대상으로 사용했다. 생성 원본 픽셀과 알파는 수정하지 않았다. 플레이 PNG의 최대 알파가254이므로 렌더러가 물리 바닥 아래를 먼저 어둡게 채워 원경이 단면에 비치지 않게 한다.

가까운 천장은 기존 `opening-cave-stalactite-shadow-v1.png`, 양끝의 작은 앞 바위는 `opening-cave-depth-v1/near-small-stones.png`를 재사용한다. 천장 중앙에는 실제 추락 통로가 열려 있다. 색조·시차·배치·안개는 `data/landing-chamber.json`에서 조정한다.

[현재 게임 화면·재현](../../../docs/landing-chamber-depth.md)
