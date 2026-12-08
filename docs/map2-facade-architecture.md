# 맵 2 외벽과 건축물 경계

2026-12-08. 상승로를 거대한 두 유적 건물 사이의 빈 공간으로 읽히게 하는 미술 보강이다. 기존 청회색 벽돌과 원경·중경을 유지하고, 가까운 건물의 모서리 두께·층별 돌출·하단 받침을 분명하게 했다. 좌우 몰딩과 창의 높이·폭을 다르게 두어 하나의 실내 벽이나 대칭 승강로처럼 보이는 인상을 줄였다.

| 표현 | 재사용한 자산과 처리 |
| --- | --- |
| 모서리 석조 기둥 | 맵 1의 `assets/terrain/ruins-carved-pillar-v1.png`를 청회색으로 보정하고 기존 접촉면 안쪽에 배치 |
| 수평 몰딩과 받침 | `map2-platform-masonry/gallery-band.png`, `wall-bracket.png`를 비대칭 층 위치에 배치 |
| 어두운 아치창 | `map2-city-midground-v1/facade.png`의 등불 없는 창 부분을 UV로 재사용하고 벽 안쪽으로 후퇴시킴 |
| 왼쪽 하단 | `gallery-arches.png`, `broken-piers.png`, `broken-corbels.png`와 띠장을 조합해 두께·파손·밑면 그림자 표현 |
| 정상 출입구와 발코니 | 기존 `map2-summit/door-frame.png`, 부조 기둥·덧돌·아치 받침을 재사용해 어두운 안쪽 회랑과 외벽 연결부를 표현 |

`map2_facade_art.py`는 외벽을 그린 뒤 장식을 같은 월드 변환으로 합성한다. 노출된 모서리에는 약한 청록 환경색을 주고, 건물 안쪽·받침 밑면·겹치는 틈은 어둡게 둔다. 새 광막이나 밝은 점광원을 덧씌우지 않으며 실제 발판의 밝은 보행선이 우선 읽히게 한다.

배치는 `data/sections/map2-ascent.json`의 렌더 전용 `facade_architecture.walls`에서 기존 외벽 ID별로 관리한다. `pilaster_width`는 기둥 폭, `projection`은 얕은 통로 방향 돌출이다. `moldings`의 `y/width/depth/support_depth`는 몰딩 상단과 본체·받침 규격이며, `windows`의 `y/width/height/inset`은 창의 중심 높이·크기·벽 안쪽 거리다. `foundation.width/depth`는 해당 외벽 하단에 붙는 받침의 폭·깊이다. 생략하면 빈 장식 설정이 기본값이고 각 벽의 부분 설정에는 기본 규격을 채운다.

입력은 기존 외벽 참조, 유한한 양수와 벽 안의 창 배치를 검증한다. 돌출은 주인공 폭의 절반 이하로 제한하고, 오른쪽 레이저 높이에는 받침 그림자까지 포함해 돌출 장식을 두지 않는다. 왼쪽 하단의 얕은 받침은 y350..440에 두어 입구 점프 여유를 남긴다. 모든 장식은 비충돌이며 기존 지형·발판 위치·동선·레이저·유물·석궁·카메라·배경 설정은 보존한다. 정상 발코니의 받침 변경도 그림에만 적용한다.

참고는 [HK-CT-03](references/hollow-knight-silksong/index.html#HK-CT-03)의 선명한 보행면과 어두운 양옆 구조, [HK-CT-04](references/hollow-knight-silksong/index.html#HK-CT-04)의 층·창 반복과 앞뒤 대비, [HK-EX05](references/hollow-knight-silksong/index.html#HK-EX05)의 수직 기둥·수평 받침·먼 건물 사이 깊이 원리다. 원작 형태나 조명을 그대로 복제하지 않고 RelicEscape의 기존 자산과 재질에 적용했다.

[현재 전체 이미지](map2-underground-city/overview.png) · [입구](map2-underground-city/entry.png) · [입구 점프](map2-underground-city/entry-jump.png) · [레일 출발대](map2-underground-city/rail-dock.png) · [정상 출입구](map2-underground-city/summit.png) · [정상 점프](map2-underground-city/summit-jump.png) · [동선과 검수 기록](map2-underground-city/README.md)

최종 검수는 관련 자동 검사68개와 기존 입력1501프레임 재생을 통과했다. 추가로 왼쪽 하부 점프와 [아치 내부 천장 점프](map2-underground-city/entrance-interior-jump.png)를 확인했다. 아치의 곡선 어깨를 실제 천장 위로 확장해 머리 겹침을 조정했고 실제 천장3300과 바닥3038은 유지했다. 기존 충돌 객체·기믹·카메라·배경 설정은 작업 전과 동일하며, 원경 단독/원경+중경 캡처도 바이트 단위로 일치한다.
