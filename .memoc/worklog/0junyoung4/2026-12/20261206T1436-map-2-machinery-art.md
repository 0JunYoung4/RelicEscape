---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-06T14:36:24
updated: 2026-12-06T14:36:24
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 레일·조작 장치·레이저 피드백

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-06T14:36:24

## Summary

- 레일 소켓과 운반부, 유물 받침, 차폐문 레버, 복구 장치를 상태에 맞는 발광과 짧은 조작 안내로 표시한다. 레버와 문 개방은 같은 상태를 사용하고, 운반부가 도착하면 유물로 이동하라는 문구를 표시한다. 장치 범위는 Ctrl+H에서 확인한다.
- 레이저 발사구는 벽면을 따라 움직인다. 휴지 상태, 황색 점선 예고와 붉은 빔을 구분하며, 실제 피해와 같은 사각형을 사용해 차폐벽에서 빔과 발광을 자른다. [장치 파츠와 표시](../../../../assets/terrain/map2-machinery/README.md)

## Verification

- 일반·디버그 SDL 재생에서 정상 문에 체력 100으로 도착했다. 일반 1,337프레임의 진행 상태와 충돌·기믹 데이터가 ccdc97d와 일치했다. 상하 개구부와 차폐 경계에서 화면과 피해를 비교했다.
- 레일 중앙에서 양방향 타격, 도착 후 유물 이동, 유물 설치·문 개방·복귀, 복구 장치 우선순위를 확인했다. 발표용 본편 진입 잠금으로 검수는 `--map2-blockout`에서 실행했다.
