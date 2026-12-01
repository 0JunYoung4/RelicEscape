---
memoc: true
type: worklog
scope: project-memory
actor: codex
status: complete
created: 2026-11-30
updated: 2026-12-01T07:45:49
tags:
  - memoc
  - memoc/worklog
---
# 시작 동굴의 광원과 차폐에 따른 레이어 그림자

- 사용자: 화면 앞 바위는 빛을 받지 않는 영역이므로 레이어별 광원/그림자 처리를 하고 프로젝트 기본 규칙으로 삼는다.
- AGENTS.md·MAP_VISUAL_GUIDE.md·06에 깊이/광원 위치방향범위/차폐, 직사·산란·주변광 분리와 차폐 전경의 하이라이트 억제 기준을 추가했다.
- `opening_cave_art.py`에 카메라와 독립적인 입구 노출장, 원경/중경/바닥/천장/벽별 shading을 적용했다. 석순은14/21/28의 주변광만 받고 입구광막은 중경 뒤에 둔다. 중경 밑동과 바닥 깊이의 그늘은 정적으로 근사한다.
- 바닥의 메시 전환에서left/right·UV경계를 유지해 붕괴 구멍을 보존했다. 원본 PNG/알파·배치·물리판정은 유지했다.
- 관련10개 검사 통과(기존/near차폐/mid노출9개18.315초, 구멍 회귀1개1.693초). SDL입구/중앙/문양/점프/붕괴와 단독층9장·이동24프레임을 확인했다. 실시간 그림자 투사나 성능 측정은 하지 않았다.
- memoc wrapper는npx 부재로 실행하지 못해 필요한 파일을 직접 갱신하고 링크를 별도 검수했다.
- [미술 명세와 화면](../../../../docs/opening-cave-depth.md) · [공통 지침](../../../../MAP_VISUAL_GUIDE.md#7-조명과-접지감)
