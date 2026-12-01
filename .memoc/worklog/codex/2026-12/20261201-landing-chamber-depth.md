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
# 첫 동굴 추락 착지방 레이어 분리

- 첫 동굴붕괴 후`landing`의한장배경을원경/중경/플레이로분리했다. HK-CT-05의먼아치·중경기둥·선명지형원리로내장image_gen3개를제작하고alpha/원본을유지했다.
- 시차.25/.60/1.0과뒤안개/산란광/중경앞공기층,천장/단면그늘/앞바위1.10으로원근을맞췄다. 천장과작은앞바위는기존자산재사용이다.
- `OpeningCave`공유캐시와latefalloldimagealpha전환,`LowerCaves`landingzoom.37로정상추락/로드구도일치. geometry·오른쪽E출구유지.
- 관련28검사44.628초+최종미술2개0.443초통과. 실제조사/붕괴/추락/기상39프레임과왕복보행72프레임/중앙·양끝·단독층을확인했다. 전체화면수동장시간/성능미측정.
- [현재명세·화면·프롬프트](../../../../docs/landing-chamber-depth.md). memoc로컬runtime부재로필요메모리를직접갱신하고변경링크를검사했다.
