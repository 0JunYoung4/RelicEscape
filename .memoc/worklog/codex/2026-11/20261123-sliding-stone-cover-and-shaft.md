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
# 하강 통로 이미지와 우측 슬라이드 덮개

- 요청: 어색한 통로 그림 재제작, 바닥과 같은 바위 덮개가 오른쪽으로 이동. 닫히면 지하 숨김, 개방된 통로만 노출, 좌우 벽 내부 암전.
- 기존 방을 스타일 참조로 내장 imagegen 사용. moss-combat-descent-shaft-v1(724×2172), moss-combat-floor-cover-v1(알파 크롭2088×320) PNG·원본·프롬프트·JSON 저장.
- 기존 반복 돌기둥과 양갈래 덮개 제거. 단일 바위 덮개가0.7초 smoothstep으로 우측 바닥 속으로 이동. 열린 폭에 맞춘 SDL 클립으로 통로/노출 벽면만 그린다.
- 바닥 밑56·좌우 벽 속64 월드부터 검게 가린다. 입구 문틀은 보존. 이미지 내부 경계136/589와 착지2038을 실제 폭300/깊이960에 환산해 캐릭터/벽/바닥 위치를 맞췄다.
- 충돌도 남아 있는 덮개 부분으로 축소, 개방 시작 시 ground_y=-960으로 전환해 노출된 왼쪽부터 낙하 가능. 같은 방 유지/사망·R 초기화/전멸 판정 유지.
- 신규3개 검사(닫힘·부분·개방 픽셀 마스크, SDL 클립 복원, 부분 개방 좌우 발판 지지) 및 전투방25개 통과.
- docs/combat-shaft-v2-{closed,half-open,open,landing}.png 및 opening.gif로 실제 SDL 검토.
- 최종 전체162개 테스트(64.509초), 컴파일 통과. 최신 전체 방 이미지 갱신.
