# 맵 2 두 건물 사이 지하 도시 후경

이 폴더는 거리별 분리 이전의 합성 원화다. 현재 게임은 [먼 도시 원경 v3](../map2-ascent-background-v3/README.md)와 [독립 도시 중경](../map2-city-midground-v1/README.md)을 사용한다.

2026-12-08. 상승로는 거대한 동굴에 세워진 높이가 다른 두 건물 사이의 틈이다. 뒤에는 먼 석조 외벽, 둥근 지붕, 끊어진 연결교와 작은 창의 불빛이 보인다. 윗부분은 자연 암반 천장으로 닫혀 있으며 하늘·구름·햇빛·지표로 열린 구멍을 그리지 않는다.

내장 ImageGen으로 만든 `background-source.png`는 1024×1536 RGB PNG다. `upper.png`는 원본 0~511행, `middle.png`는 512~1023행, `lower.png`는 1024~1535행이다. 세 조각을 연결하면 원본과 픽셀 단위로 일치한다. 게임에서는 기존 공통 원점과 시차 0.25를 유지한다. 후경의 암반광과 안개는 지형·캐릭터 앞에 덮지 않는다.

`HK-CT-05`의 층진 도시 외벽과 옥상 실루엣, `HK-EX05`의 먼 건축물 대비를 참고하고 RelicEscape의 기존 청회색 석재와 청록 암부를 사용했다. 원작 이미지는 게임 텍스처로 사용하지 않았다. [생성 지시문과 최종 지하 도시 수정](background.prompt.txt)

오른쪽 건물은 정상보다 낮은 옥상과 [돔 지붕](../map2-exterior-roof-v1/README.md)에서 끝나며, 왼쪽 정상은 문틀 없이 건물 안으로 계속되는 [수평 통로](../map2-summit/README.md)다. [전체 이미지](../../../docs/map2-underground-city/overview.png) · [실제 카메라와 검수](../../../docs/map2-underground-city/README.md)
