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
# 전투방 낙하 착지대 표지판 배치

- 사용자 요청: 제작한 오른쪽 표지판을 전투방에서 떨어진 아래에 배치.
- A 착지점10775/85의 오른쪽10970/80에 발을 두었다. 원화2028/409·외형폭100px=월드250. 바닥에5만큼 묻고 지형과같은시차1.0/배우뒤/충돌없는장식으로 그린다.
- `data/map1-layout.json`의 `landing_sign_position`/`landing_sign_width`, `map1_layout.py`의 기존point/positive검증과 구형파일 기본값을 사용한다. 소스 PNG는 수정하지 않고 별도JSON의 외형bounds/발pivot으로 접지한다.
- 전투완료→중앙낙하→착지→표지판지나우측이동을 SDL 실제업데이트로 확인했다. [착지화면](../../../../docs/landing-right-direction-signpost.png), [이동14프레임](../../../../docs/landing-right-direction-signpost.webp).
- 기존 맵설정/A동작/A미술/전투개방20검사 통과. 누락설정 기본값/음수폭 거부도 확인했다. 전체화면수동플레이는 미측정이다.
