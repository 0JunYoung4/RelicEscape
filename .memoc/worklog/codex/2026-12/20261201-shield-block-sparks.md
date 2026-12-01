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
# 방패에 막힌 공격의 불꽃 표시

- 사용자 요청에 따라 방패 정면 방어 순간 흰 접촉 섬광·금빛 파편7개·낙하 불티3개를 재생한다. 같은 베기의 새 정면 방어에만1회 생성하고, 접점은 방패 앞면/공격 겹침 높이의 월드 좌표에 고정한다. 좌우 반전·공중·아래베기에도 연결하며 기존 반동45/135·피해0·히트스톱0은 유지한다.
- pixelfx 스킬로 별도 투명96×72×13프레임 시트를 제작·내보냈다. pivot18,36·17ms/장·총221ms, 마지막은투명. 원본recipe·재현도구·MIT출처를 assets/effects/shield-block-sparks-v1에 둔다. 크기는 gameplay.shield.block_spark_scale2.0, 이전 설정 기본값·입력검증을 갖췄다.
- ShieldSoldier생성때Animation을미리준비하고 ShieldBlockImpact는기존hit_impacts/렌더순서를재사용한다. 기존HitImpact에도duration을붙여각효과의시간에소멸한다. 새효과6·반동9·설정7·일반명중/히트스톱/골렘31·하단B왕복8까지총61검사가통과했다. 실제SDL좌우 .45/1.1배22프레임,반동4상태17프레임으로불꽃1회·소멸·피해0을확인하고자동검사에서추가I/O없음을확인했다. 전체화면장시간수동/실기기성능은미측정이다. [화면·영상·재현](../../../../docs/shield-block-sparks.md)

pixelfx 저장소는 최초 샌드박스 DNS 실패 뒤 승인된 git clone으로 가져왔고 check1개/실패0/경고0을 확인했다. memoc CLI는 npx 부재로 실행되지 않아 rg 검색과 메모리 직접 갱신으로 대체했다. 위키는 수정하지 않았다.
