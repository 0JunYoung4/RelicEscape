# 방패에 막힌 공격의 불꽃 표시

방패 골렘의 정면에 공격이 막히는 순간, 실제 방패 앞면에서 작은 상아색 섬광과 금빛 불꽃이 튄다. 약 0.22초의 짧은 접촉 효과로 방어 성공을 보여 주고, 기존 주인공 반동(지상45·공중135)은 함께 재생한다.

## 동작

- 기존 정면 방어 판정에서 새로 소비된 베기 번호를 확인해 한 번만 생성한다. 같은 베기의 연속 접촉, 빗나감·죽은 적·후면 명중에는 방패 불꽃을 생성하지 않는다. 후면의 실제 피해 표시는 기존 효과를 사용한다.
- 방패 앞면의 월드 좌표와 공격 판정이 겹치는 높이에 접촉점을 둔다. 오른쪽 방패에서는 오른쪽으로, 왼쪽 방패에서는 기준점과 그림을 함께 반전해 왼쪽으로 불꽃이 퍼진다. 공중·아래베기도 같은 접점 규칙을 쓴다.
- 생성 당시 좌표를 유지하므로 주인공 반동이나 방패의 후속 이동을 따라 끌려가지 않는다. 기존 효과 목록에서 나이를 갱신하고, 해당 효과의 재생 시간이 끝나거나 방을 전환하면 지운다.
- 적 체력·몸체 피해 플래시·히트스톱은 방어의 기존 동작을 유지한다. 일반 적과 방패를 같은 베기로 맞히면 각각의 피해 효과와 방패 불꽃을 표시한다.

## 자산과 설정

[pixelfx 스킬](../.agents/skills/pixelfx/SKILL.md)로 독립된 투명 시트를 제작했다. [에셋 README](../assets/effects/shield-block-sparks-v1/README.md)에 원본 코드, 재현 방법, MIT 출처 고지와 제작 검사를 기록했다.

| 항목 | 데이터 |
| --- | --- |
| 시트와 프레임 | `assets/effects/shield-block-sparks-v1/shield-block-sparks.png` / `.json`, 96×72px ×13장 |
| 접촉 기준점 | JSON의 `meta.pixelfx.pivot: [18,36]` |
| 재생 시간 | JSON `frames[].duration`의17ms를 누적해 총221ms, 마지막은 투명 |
| 게임 크기 | `data/gameplay.json` → `shield.block_spark_scale: 2.0`, 원본1px=월드2단위 |
| 준비 시점 | `ShieldSoldier` 생성 시 미리 읽음. 공격이 막히는 프레임에는 이미지·텍스처를 만들지 않음 |
| 수명과 그리기 | `ShieldBlockImpact`를 기존 `hit_impacts`에 넣어 주인공을 그린 뒤, 가까운 전경을 그리기 전에 합성 |

크기 키가 없는 이전 설정에는2.0을 사용하며 잘못된 타입·0·음수·유한하지 않은 값은 거부한다. 크기는 게임을 완전히 다시 실행하면 반영된다. 프레임 시간과 기준점은 제작 시트와 함께 수정한다.

## 재현

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_shield_block_effect tests.test_shield_recoil tests.test_game_config
.\.venv\Scripts\python.exe tools/preview_shield_recoil.py
.\.venv\Scripts\python.exe tools/preview_shield_block_sparks.py
```

[반동과 불꽃의 비교 영상](attack-recoil/shield-comparison.webp) · [반동·체력 기록](attack-recoil/shield-trace.json)

자동 검사는 효과6개·반동9개·하단B8개·설정7개·일반명중/히트스톱/골렘31개, 총61개가 통과했다. 효과 생성·접점·좌우 반전·독립 수명·구역 전환 초기화·추가 이미지 로딩 없음·렌더 상태 복원을 확인했고, 기존 B구간 왕복도 재현했다.

실제 SDL 스프라이트와 본편의 공격·반동·효과 갱신 경로로 확인했다. 전용 미리보기에서 좌우 방향을 카메라0.45배와1.1배로 나란히 재현하고, 한 번 만든 불꽃의 중복 없음·221ms 소멸·피해0·히트스톱0·SDL 오류0을 확인했다. [좌우 불꽃 영상](shield-block-sparks/block.webp)과 [상태 기록](shield-block-sparks/verification.json)을 보관한다. 전체화면 장시간 수동 조작과 성능은 별도로 측정하지 않았다.

![좌우 방패 접촉과 게임 크기 비교](shield-block-sparks/contact.png)
