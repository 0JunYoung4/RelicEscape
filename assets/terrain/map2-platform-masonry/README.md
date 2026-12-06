# 맵 2 성채 상승로 석재 발판

`balcony.png`는 벽 쪽 접합부와 짧은 돌출부, `step.png`는 낮은 석재 몸체, `gallery.png`는 끊긴 끝과 회랑 부조를 표현한다. 기존 [석재 발판](../map2-stone-platforms-v3/README.md), [입구 지형](../map2-entry-terrain-v1/README.md), [성채 구조](../map2-platform-forms-v4/README.md)의 석재와 부조를 재구성했다.

본체 3장은 384×96 RGBA 이미지다. 처음과 끝 64픽셀은 끝단으로, 가운데 256픽셀은 반복 구간으로 사용한다. 밝은 첫 행은 충돌 사각형의 윗면에 붙는다. 벽 접합부는 원본 기준 오른쪽이며, 왼쪽 벽에서는 발판과 받침을 함께 반전한다.

받침 3장은 발판 본체 뒤에 그리는 장식 이미지다. `wall-bracket.png`는 벽 쪽 돌출 받침, `broken-corbels.png`는 부서진 밑돌, `gallery-arches.png`는 회랑 아치다. 배치는 [상승로 데이터](../../../data/sections/map2-ascent.json)의 `platform_art`에서 발판 ID별로 설정한다. `support.span`은 발판 왼쪽부터 잰 시작·끝 비율이고 `support.depth`는 충돌 몸체 아래로 내려가는 월드 단위다.
