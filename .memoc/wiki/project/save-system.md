---
memoc: true
type: wiki
scope: project-memory
updated: 2026-12-01
status: active
tags:
  - memoc/wiki
  - save-system
  - memoc
  - memoc/project-wiki
  - memoc/project-doc
created: 2026-12-01T07:45:49
confidence: medium
---
# 세이브 선택과 자동 저장

`main.py` 기본은타이틀→3슬롯→새게임/로드→첫동굴/안전재개다. 개발용바로시작옵션은세이브를사용하지않는다. `save_game.py`는버전/체크섬/원자교체/백업/손상원본보존, `save_state.py`는유물·전투완료·A봉인/C체크포인트/B1/비밀방·처치정보와안전재개를담당한다. `autosave.py`는5초/방·진행변경/최종flush와실패재시도를관리한다. 시간은HitStopClock.reset과분리한다.

위험한공중·레일·보스상태는안전지점으로재개한다. 전투방진행중은새시도,완료상태는유지한다. preparedroute의존재만으로전투완료를추정하지않으며,장치가미활성인경로에서도처치기록이있으면해당경로를복원한다. 체크섬은표시명정규화전원본payload로검증해후속번역이기존세이브를무효화하지않게한다.

세이브UI는개별투명원화5종과한국어폰트를사용하며키보드/마우스/덮어쓰기기본취소/더블클릭방지를제공한다. [사용과재현명령](../../../docs/save-system.md), [원화·정확한프롬프트](../../../assets/ui/save-menu-v1/README.md). 관련89검사와실제SDL화면을확인했다. 전체화면장시간/강제전원차단은미시험이다.

## Related

- [프로젝트 허브](README.md)
- [현재 상태](../../02-current-project-state.md)
- [저장 명세](../../../docs/save-system.md)
