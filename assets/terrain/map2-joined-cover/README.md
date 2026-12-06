# 맵 2 ㄱ자 엄폐 회랑

`cover-gallery.png`는 상단 레이저 엄폐벽에서 출구 회랑으로 이어지는 석조물이다. [기존 발판](../map2-platform-masonry/README.md)과 [세로 벽](../map2-wall-masonry/README.md)의 청회색 석재, 가로 돌쌓기, 어두운 밑면에 맞춰 다시 칠했다. 회랑 앞면에는 얕은 아치 하나를 두고, ㄱ자 안쪽은 낮은 곡선 몰딩으로 이어진다. 1100×1452 RGBA 이미지를 `x280..830, y2134..2860`에 월드 단위당 2픽셀로 배치한다.

[상승로 데이터](../../../data/sections/map2-ascent.json)의 `cover_gallery`는 `upper-cover`와 `cover-exit`을 함께 그린다. 두 지형의 충돌 사각형, 발판 높이와 레이저 차단 면은 각 오브젝트에서 사용한다.

내장 이미지 생성으로 처음 원화를 제작하고 주변 발판·벽 텍스처를 참조해 재도색했다. 게임용 이미지의 알파 채널은 원화 배치에 사용한 값과 픽셀 단위로 같다. [최초 원화 프롬프트](cover-gallery.prompt.txt) · [색과 재질 조정 프롬프트](cover-gallery-harmonize.prompt.txt)
