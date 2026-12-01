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
# 보스 낙하 예고를 그림자로 변경

2026-11-30, Codex.

- 사용자 요청: 현재 주황색 낙하 표식 대신 그림자 형태로 표시한다.
- `MAP_VISUAL_GUIDE.md`의 공격 예고·착지 가독성과 실제 판정에 그림 맞추기 기준을 확인했다. 낙하 표식만 바꾸고 맵 미술·카메라·공격 조건은 유지한다.
- 기존 방 접지 그림자의 `_pool_image`를 재사용해 짙은 청흑색(4,9,14), 중심 알파225·외곽0의 타원 그림자를 만들었다. `assets/concepts/b1-hermit-crab/boss-landing-shadow-v2.png`(240×27 RGBA),4배 미리보기와 메타데이터를 저장했다.
- `tools/b1_encounter_stage.py`의 `jump_marker`만 새 PNG로 연결했다. 주황 테두리와 중앙선은 제거했으며 `_draw_jump`의 위치·표시 구간·폭·자갈과 집게 표식은 그대로다. v1은 이전 주황 표식의 추출 기록으로 보존했다.
- 첫 SDL 캡처에서 기존 접지 그림자의 감쇠를 그대로 쓴 버전이 바닥에 희미하게 섞여, 중심의 진한 면적을 넓혔다. 원래 풀 알파a에서 t=min(1,a/40), 최종 알파225*t*t*(3-2*t)를 사용해 같은 폭·중심 알파225와 부드러운 가장자리를 유지했다.
- 실제 SDL960×540 보스전 전후 비교·변경 후 화면·그림자 확대본을 직접 열어 주황 표식 제거와 바닥 그림자 가독성을 확인했다. `docs/b1-landing-shadow-comparison.png`, `b1-landing-shadow.png`, `b1-landing-shadow-detail.png`, `b1-landing-shadow.gif`에 보관하고 재생성은 `tools/preview_b1_landing_shadow.py`다. GIF는31개 인코딩 프레임·1.7초다.
- 낙하 목표 고정/벽 근처 회피·단발 피해/회복·2연속 재조준/최종 반격의 기존 검사3개가22.301초에 통과했다. 마지막 알파 가독성 조정은 이미지 픽셀만 바꿨으며 크기·런타임·판정을 바꾸지 않아 검사 반복은 생략했다. PNG240×27/RGBA/알파0~225, 컴파일·diff·메모리765B를 확인했다. 전체화면 수동 플레이·성능은 재측정하지 않았다.
- `memoc` 래퍼는 `npx` 미탐지로 실행되지 않아 관련 메모리를 먼저 `rg`로 검색하고 필요한 메모리만 수동 갱신했다.
