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
# 녹색 거리 이미지 수집과 미술 분석

2026년11월23일. 녹색 거리 이미지를20장 이상 조사해 프로젝트에 활용하도록 정리하고, 전경 그림자·배경층·조명도 구별해 달라는 요청을 처리했다.

## 산출물

- `docs/references/hollow-knight-greenpath/`: 녹색 거리39장·비교6장, sources.json, analysis.json, CSV, 전체 분석 README, 검색 가능한 오프라인 HTML, 연락표4장, 주석8장, 확대 자료1장, 재생성 스크립트2개.
- `docs/hollow-knight-greenpath-study.md`: 맵 문법·텍스처·색·몬스터·현재 프로젝트 비교·제작 우선순위.
- `docs/hollow-knight-layer-lighting-study.md`: 원경/중경/플레이 지형/전경 구별, 검은 면의 역할, 조명 분류와 주석, 현재 구현 연결, 합성 순서와 제안값.
- 기존 README와 미술 방향 문서에 자료 링크 추가. 새 제안은 확정 결정이나 게임 구현으로 기록하지 않음.

## 검증

45개 이미지 디코드·크기·해시 및 고유 SHA-256 확인. 녹색 거리39장 중 개발 중 공식 자료3장. 같은 공략 연속 장면은 서로 다른 방으로 세지 않음. HTML45카드·54개 이미지 참조, CSV45행, 새 문서/갤러리 로컬 링크 누락0. JS 문법과 git diff --check 통과. 전체45장 연락표와 대표8개 주석·확대 자료를 시각적으로 확인. 자료 폴더 약20.6MiB.

브라우저 미리보기는 로컬 HTTP 접속 타임아웃, file 프로토콜은 도구 보안 정책 차단. 다른 브라우저나 우회 경로는 시도하지 않음. 실제 필터/모달 클릭과 브라우저 레이아웃 검증은 미완료. 이미지와 문서 자체는 로컬 보관 완료.

memoc 래퍼는 로컬 런타임 부재 및 npx 미탐지로 search/work/ingest/lint-wiki 사용 불가. 필요한 메모리와 작업 로그만 직접 작성하고 링크를 검사함. 기존에 진행된 기둥·천장·카메라 작업의 코드/테스트/메모리 변경은 보존함.

## Related

- [조사 지식 기록](../../../wiki/knowledge/greenpath-art-study.md)
- [분석서](../../../../docs/hollow-knight-greenpath-study.md)
