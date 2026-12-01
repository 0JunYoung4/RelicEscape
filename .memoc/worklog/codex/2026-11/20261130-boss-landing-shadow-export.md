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
# 보스 낙하 위치 그림자 이미지 추출

2026-11-30, Codex.

- 사용자 요청: 보스전에서 보스가 떨어지는 위치의 그림자 이미지를 별도 파일로 제공한다.
- 현재 낙하 예고는 `tools/b1_encounter_stage.py`의 `_attack_marker(JUMP_HALF_WIDTH, 27)`로 생성하는 타원이다. 공중에서 숨기는 일반 접지 그림자와 구분해 확인했다.
- 생성 함수의 SDL 업로드만 PIL 이미지 반환으로 대체하여 원본 픽셀을 `assets/concepts/b1-hermit-crab/boss-landing-shadow-v1.png`로 저장했다. 240×27 RGBA, 알파0~239이며 기존 색·테두리·중앙선을 그대로 유지했다.
- `boss-landing-shadow-v1-preview.png`는 최근접4배 확대본(960×108), `.json`에는 생성 함수·표시 구간·크기·해시를 기록했다. 확대본을 직접 열어 외곽과 투명 배경을 확인했다.
- PNG 재로딩 픽셀 일치, 원본 알파 범위와 확대본의 축소 왕복 일치를 확인했다. 게임 코드·로딩 목록·보스 공격 동작은 변경하지 않았다.
- `memoc` 래퍼의 `npx` 미탐지로 관련 메모리를 먼저 `rg`로 검색하고 이 기록과 현재 상태를 수동 갱신했다.
