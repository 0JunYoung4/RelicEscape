# 맵 2 석조 외벽 원화와 시점 조정

2026-12-08. 기존 청회색 석재·두 아치창을 보존하면서 외벽의 시점을 횡스크롤 지형에 맞췄다. 현재 왼쪽은 `left-facade-orthographic-v2.png`, 오른쪽은 기존 `right-facade.png`를 사용한다. 각724×2172 RGB이며 내장 ImageGen 생성 원본을 그대로 복사했다. `left-facade.png`는 이전 작업의 원본이다.

| 자산 | 역할 |
| --- | --- |
| `left-facade-orthographic-v2.png` | 이전 왼쪽 원화의 하단8%만 수직 석재 정면·수평 하단선으로 편집. 넓은 사선과 검은 사다리꼴 밑면을 줄임 |
| `right-facade.png` | 무거운 석재와 절제된 설비 홈의 방어 시설. 기존 원화 재사용 |
| `left-facade.png` | 두 창과 낡은 문양·원래 기단을 가진 편집 원본. 이전 설정 호환용 |

`Map2FacadeArt`는 각 원화를 전체 건물 높이에서 한 번 사용한다. 왼쪽 y350..3580, 오른쪽 y−420..2900과 접촉면 x0/1120은 기존과 같다. `source_return_width=96`은 원화에서 정면과 측면을 나누는 원래 월드 폭, `return_width=24`는 화면에 남길 좁은 가장자리 폭이다. 정면의 돌을 늘이지 않고 통로 쪽으로72월드 이동하며 측면은 정면에 인접한24월드만 잘라 쓴다. 깊고 검은 나머지 면은 그리지 않는다. 상·하단과 입구 앞벽은 같은 UV·월드 원점을 공유한다.

가장자리에는 좁은 음영과 돌 줄눈을 남긴다. 실제 발판과 접합부, 레이저 장치는 같은 월드 카메라 변환을 사용한다. 통로 깊이96은 `boss_passage.depth`에 따로 두어 외벽 가장자리 폭 조정이 입구를 바꾸지 않게 했다. 통로 앞벽의 투명도는 호출별 정점 알파로 전달하며 공유 텍스처의 알파는 바꾸지 않는다.

최신 편집은 [작업 전 실제 입구 화면](../../../docs/map2-passage-reveal/before-entry-jump.png)을 시점·재질 기준으로 사용했다. `HK-CT-05`는 수평·수직의 지형 실루엣과 석재 깊이 원리의 참고다. 최초 v1은 [사용자 가이드](../../../docs/references/map2-architecture-guide.png)의 정면·측면 구성을 참고했다.

[최신 정확한 편집 지시문](left-facade-orthographic-v2.prompt.txt) · [원본 왼쪽 지시문](left-facade.prompt.txt) · [오른쪽 지시문](right-facade.prompt.txt) · [생성·참고·해시 메타데이터](metadata.json) · [실내 공개 연출과 검수](../../../docs/map2-passage-reveal.md) · [전체 이미지](../../../docs/map2-underground-city/overview.png)
