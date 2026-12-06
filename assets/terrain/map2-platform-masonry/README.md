# 맵 2 성채 상승로 석재 발판

`balcony.png`는 벽 쪽 접합부와 짧은 돌출부, `step.png`는 낮은 석재 몸체, `gallery.png`는 끊긴 끝과 회랑 부조를 표현한다. 기존 [석재 발판](../map2-stone-platforms-v3/README.md), [입구 지형](../map2-entry-terrain-v1/README.md), [성채 구조](../map2-platform-forms-v4/README.md)의 석재와 부조를 재구성했다.

본체는 384×96 RGBA 이미지다. 처음과 끝 64픽셀은 끝단으로, 가운데 256픽셀은 반복 구간으로 사용한다. 밝은 첫 행은 충돌 사각형의 윗면에 붙는다. 벽 접합부는 원본 기준 오른쪽이며, 왼쪽 벽에서는 발판과 받침을 함께 반전한다. 시작대에는 `gallery-band.png`의 낮은 석재 띠, 상단 회랑에는 `gallery-broken.png`의 갈라진 단면을 사용한다.

받침은 발판 본체 뒤에 그리는 장식 이미지다. `wall-bracket.png`는 벽 쪽 돌출 받침, `broken-corbels.png`는 부서진 밑돌, `gallery-arches.png`는 회랑 아치다. 중단 레일 도크에는 `broken-piers.png`의 짧은 밑동, 상단 회랑에는 `broken-spring.png`의 끊어진 아치 시작부를 사용한다.

배치는 [상승로 데이터](../../../data/sections/map2-ascent.json)의 `platform_art`에서 발판 ID별로 설정한다. `support.span`은 발판 왼쪽부터 잰 시작·끝 비율이고 `support.depth`는 충돌 몸체 아래로 내려가는 월드 단위다. `support.wall`을 지정하면 가까운 벽면까지 받침을 그리고, 같은 카메라 변환으로 `wall-joint.png`를 벽 충돌 영역 안에 덧그린다. 접합부 이미지는 왼쪽 벽 기준이며 오른쪽 벽에서 반전한다.
