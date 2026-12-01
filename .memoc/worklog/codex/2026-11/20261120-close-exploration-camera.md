---
memoc: true
type: worklog
actor: codex
date: 2026-11-20
scope: project-memory
updated: 2026-12-01T07:45:49
created: 2026-12-01T07:45:49
status: active
tags:
  - memoc
  - memoc/worklog
---
# 일반 탐험 카메라 근접

## Summary
- 사용자 요청: 일반 탐험은 가까운 카메라, 넓은 구도는 일부 유물 활용 구간과 보스전에서 사용한다.
- Camera의 기본 배율을 0.5로 설정하고 동굴에 적용했다. 시험 맵은 명시적 1/3배를 유지한다.
- Camera.y와 동굴 레이어의 세로 변환을 추가해 확대해도 바닥을 화면 y130에 유지한다. 물리 크기·이동 속도·지형은 변경하지 않았다.
- README와 메모리의 항상 넓은 구도 지침을 현재 사용자 선호로 교체했다.

## Verification
- 78개 테스트 통과. 동굴 재진입 검사에서 시야 폭 1920, 바닥 화면 y130을 확인한다.
- SDL 소프트웨어 렌더 입구·중앙·문양문 화면을 시각 확인했다. SDL 오류 없음.
- memoc 런타임/캐시 부재로 메모리는 직접 갱신하고 문서 상대 링크를 별도 확인한다.
