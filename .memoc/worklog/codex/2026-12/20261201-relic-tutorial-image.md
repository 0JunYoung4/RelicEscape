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
# 첫 유물 획득용 사용법 안내 이미지

- 사용자 요청: 첫 유물 획득 시 보여 줄 사용법이 기록된 이미지를 제작한다.
- `assets/ui/relic-tutorial-v1/usage-guide.png`: 내장 image_gen으로 제작한 1672×941 RGBA 석판형 안내. E 설치→E 순간이동·자동 회수→Q 3초 내 1회 복귀, C 유지 시 유물 위치 보기와 소지 조건을 한글로 기록했다.
- 미술 참고: 로컬 카탈로그에서 SS-UW-01을 검색·열람했고 기존 세이브 UI 석재, 승인 캐릭터 source-v3, 육각 유물 원화를 확인했다. 정확한 프롬프트와 판단은 같은 폴더에 보관한다.
- 코드·README·gameplay.json을 대조하고 이미지 문구·방향, PNG 디코딩·알파 범위·투명 모서리를 확인했다. 게임 이벤트 연결은 요청 범위가 아니므로 수행하지 않았다.
- memoc 래퍼의 search는 로컬 런타임·npx 부재로 실행되지 않아 메모리 파일을 직접 검색하고 이 작업 기록을 작성했다.
- [자산과 검수 기록](../../../../assets/ui/relic-tutorial-v1/README.md)
