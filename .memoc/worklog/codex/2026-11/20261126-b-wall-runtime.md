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
# B파트 석벽과 독립 레이어 적용

- 내장 ImageGen으로 A 재질의 배경·중경·전경을 별도 제작했다. A 회랑과 작은 레일 받침을 공통으로 쓰고 B 기존 지형·위험·장치 구조를 유지했다.
- A–B의 이전 푸른 원경을 제거하고 석벽을 겹쳐 연결했다. C쪽 중경은 카메라 경계에서 갑자기 꺼지지 않게 했다.
- 공통 메시·클리핑·광점 그리기를 A 구현에서 추출해 B도 재사용한다. 공통화 자체는 A 24개 화면의 픽셀 일치를 확인했다.
- [B 전후 비교](../../../../docs/b-passage-wall-comparison.jpg) · [본편 화면](../../../../docs/b-passage-wall-runtime.jpg) · [원화와 프롬프트](../../../../assets/terrain/lower-route-b-wall-v1/README.md)
- geometry baseline 일치, SDL 1207화면, 실제 점프3·두 레일 도착·비밀방3상태를 확인했다. 하단25·유물8·벽이동16 검사 통과. 장시간 전체화면 수동 조작과 기기별 성능은 미측정이다.
