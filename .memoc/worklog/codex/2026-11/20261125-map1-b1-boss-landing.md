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
# B1 바위 소라게 착지 시안

- `boss-jump-preview-v4.gif`와 `boss-jump-animation-v4.webp`를 만들었다. v3 점프의 발구름, 화면 이탈, 시야 밖 1.4초 대기와 플레이어 위치 낙하를 이어 썼다.
- 접촉 직후 발끝을 바닥에 고정하고 80ms에 걸쳐 등딱지 상단이 약 42px 가라앉도록 했다. 눌린 자세를 60ms 더 유지한 뒤 천천히 일으킨다. GIF에는 바닥을 따라 퍼지는 먼지, 돌조각, 짧은 카메라 진동을 더했다.
- 내보낸 파일에서 착지 전 프레임과 대기 시간, 착지 후 발끝 높이 및 눌린 자세 유지 시간을 확인했다.
