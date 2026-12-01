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
# 녹색 동굴 미술 방향 적용

- 사용자 요청: 녹색 거리 참고7장의 지형 암전·작은 돌/잎 질감·겹친 원경/전경 표현을 게임 맵에 적용. 후속 명시: 첫 동굴은 바꾸지 않는다.
- 내장 imagegen으로 공통 원경/바닥/벽/천장 전경4종과 불규칙한 뿌리 발판1종 생성. 원본·투명 크롭·JSON·정확한 프롬프트를 assets/terrain/green-cavern-*-v1*로 저장.
- moss_art.py의 MossCaveArt: 이끼 윗면을 기존 충돌 상면에 맞춤, 검은 몸체, 자연스러운 발판/기둥, 푸른 원경0.16 시차, 전경1.04 시차, 떠다니는 포자. 지형 위쪽의 장식 잎/뿌리만 추가.
- lower_caves.py의 이끼 통로/전투방/하강 표면에 적용. 착지방은 바닥/전경만 공통 적용. 입구 봉쇄와 덮개도 같은 표면 사용. 덮개112·중앙 적4·전멸/접근 조명/실제 충돌 유지.
- 첫 동굴에 임시 적용했던 변경은 diff 전체가 이 작업임을 확인 후 HEAD 내용으로 복원. opening_cave.py diff 없음. 첫 동굴/문양 실제 SDL 화면도 기존 상태로 다시 저장.
- 관련28개·전체165개(69.970초) 테스트 및 컴파일 통과. 실제 SDL 이끼 통로/전투방/하강 검토, gallery-parallax.gif로 이동 시차 확인.
- 기준 및 생성 파일/프롬프트: [미술 방향 문서](../../../../docs/environment-art-direction.md). 사용자 참고7장은 docs/references/green-cavern-style/에 보관.
- 마지막으로 천장 위 검은 내부에 벽 스킨이 남지 않도록 노출 범위를 실제 천장까지로 제한. 관련28개 재검사(21.985초)·컴파일·diff 검증 통과. 최신 전투방 전체 화면 갱신.
