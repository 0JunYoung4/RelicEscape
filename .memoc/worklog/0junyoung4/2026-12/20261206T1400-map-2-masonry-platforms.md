---
memoc: true
type: worklog
scope: project-memory
created: 2026-12-06T14:00:06
updated: 2026-12-06T14:00:06
status: active
tags:
  - memoc
  - memoc/worklog
---
# 맵 2 성채 상승로 석재 발판

actor: 0junyoung4
actor_source: git config user.name
branch: main
status: done
created: 2026-12-06T14:00:06

## Summary

- 기존 상승 높이를 바탕으로 하단에 짧은 디딤돌, 좌우 벽 발코니, 넓은 복구 발판을 배치했다. 석궁 첫 착지대의 벽점프 면과 레일·유물 장치의 출발·도착점은 그대로 사용한다.
- 충돌 몸체에는 발판별 청회색 PNG 끝단과 반복 가능한 가운데를 적용했다. 밑받침은 충돌 데이터 밖에 두고 본체 뒤에 그린다. 상단 큰 회랑 밑을 56월드 단위 열어 주고 정상 왼쪽 문으로 이어지는 발판에 돌 받침을 붙였다. [이미지 배치 규격](../../../../assets/terrain/map2-platform-masonry/README.md)

## Verification

- SDL 검증 재생으로 석궁, 하단 벽점프와 일반 점프, 레일 왕복, 유물 복귀, 레이저 엄폐, 정상 문 도달을 확인했다. 1,336프레임 재생, 체력 100, 새 머리 접촉과 지형 겹침 없음.
- 레일 도크 확장 시 벽점프 우회가 가능해 기존 충돌 폭을 유지했다. 최종 배치에서 우회 입력 1,024개를 표본 검사했다. 이전 발판의 저장 좌표 표본 897개를 확인했다.
- 맵 2·저장·화면 관련 테스트 76개 통과. 별도 사전 로딩 테스트의 오디오 Mock 오류는 이전 리비전에서도 재현된다. 사람 입력 감각은 미검증.
