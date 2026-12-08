# 맵 2 먼 도시와 암반 원경

2026-12-08. 기존 [지하 도시 원화 v2](../map2-ascent-background-v2/README.md)에서 중간 거리의 큰 외벽·돔·돌출 회랑을 제거했다. 먼 도시의 작은 실루엣, 낮은 대비의 창 불빛과 자연 암반 천장만 남긴 원경이다. 하늘·구름·햇빛은 없다.

내장 ImageGen으로 제작한 `background-source.png`는 1024×1536 RGB PNG다. `upper.png`는 원본 0~511행, `middle.png`는 512~1023행, `lower.png`는 1024~1535행이며 재연결 시 원본과 픽셀 단위로 일치한다. 기존 공통 원점과 시차 0.25를 유지한다.

중간 거리 건물은 이 원화에 합쳐 그리지 않고 [독립 도시 중경](../map2-city-midground-v1/README.md)으로 배치한다. `SS-CC-04`에서 거리별 대비와 공기층을 참고하고 프로젝트 기존 석재·청록 공기색을 유지했다. [실제 제작 지시문](background.prompt.txt)

[원경 단독](../../../docs/map2-underground-city/far-only.png) · [원경과 중경 합성](../../../docs/map2-underground-city/far-and-midground.png) · [현재 전체와 검수](../../../docs/map2-underground-city/README.md)
