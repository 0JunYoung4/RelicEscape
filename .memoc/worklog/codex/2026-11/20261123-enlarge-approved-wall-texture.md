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
# 기존 벽 이미지 배율 확대와 착지방 보존

- 사용자 요청: 기존 이미지가 작고 반복 접합이 어색함. 후속 명시: 이미지는 괜찮으니 교체하지 말고 크기만 조절, 발판은 유지. 처음 추락 공간도 기존 그대로.
- 벽 폭120→360·주기높이512→1536으로3배. 실제 벽 충돌 면에 맞춘 채 원본을 크게 크롭해 그린다. 그림자 폭도64→192로 비례 조정해 풀/둥근 돌이 가려지지 않게 했다.
- 기둥은 원래 폭 안에서 확대 이미지의 양끝을 크롭한다. 봉쇄 벽은 정상 벽과 같은 이미지 구간을 사용해 완전히 올라오면 위 벽과 무늬가 이어진다.
- 발판 자산/크기/배치, 바닥과 배경, 게임 충돌·진행은 변경하지 않았다. 새 플랫폼 초안은 마지막 사용자 지시에 따라 사용하지 않고 작업공간에도 저장하지 않았다.
- landing의 새 바닥/포자/전경 적용 제거. 원래 shaft 단독 렌더와 픽셀 일치 확인. 첫 시작 동굴은 opening_cave.py diff 없음.
- 전투방28개(21.997초), 유물/시작6개, 최종 입구5개(4.341초) 통과. 컴파일·diff 검사 통과.
- 실제 화면: docs/green-wall-scale-preview.png, green-style-combat-map.png, green-style-gallery.png, landing-original-preserved.png.
