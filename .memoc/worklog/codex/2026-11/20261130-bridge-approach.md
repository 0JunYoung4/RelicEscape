---
memoc: true
type: worklog
scope: project-memory
tags:
  - memoc/worklog
  - memoc
updated: 2026-12-01T07:45:49
created: 2026-12-01T07:45:49
status: active
---
# 전투방 오른쪽 봉인 통로 분리

- 사용자 요청대로 다리 왼쪽 연결부를 별도 짧은 통로로 분리하고 전투 완료 후 우측 출구를 추가했다.
- 통로0..1100·B1해제 장치340..400, 다리1100..7180. 배치·시작/귀환·고정카메라·천장 경계는 구간 JSON에서 읽고 검증한다.
- 중앙 낙하·A/B/C/B1·기존 재시작·편집기 통합 시험은 유지한다. 좌측귀환은 실제 진입원 combat/route_a를 따른다.
- 관련38검사 통과, SDL 실제 업데이트로 전투방→통로→다리→통로→전투방 왕복과50프레임을 캡처했다. 전체화면 수동 플레이/성능은 미측정이다.
- [동선과 재현 명령](../../../../docs/bridge-approach.md), [현재 이미지](../../../../docs/bridge-approach/bridge-approach-sealed.png).
- memoc 로컬 런타임이 없어 필요한 메모리와 기존 위키를 직접 갱신하고 변경 링크를 확인했다.
