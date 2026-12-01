---
memoc: true
type: wiki
scope: project-memory
status: active
updated: 2026-12-01T07:45:49
created: 2026-12-01T07:45:49
confidence: medium
tags:
  - memoc
  - memoc/wiki
  - memoc/project-wiki
  - memoc/project-doc
---
# 유물 통로의 레이어와 뒤 조명

`LowerCaves.room == "gallery"` 전용 처리다. `MossCaveArt.gallery_scenery`가 `GalleryScenery`를 지연 생성한다. 시작동굴·착지방·전투방·하단동선은 기존 렌더러를 유지한다.

- `gallery_scenery.py`: 원경0.25/중경0.60/근접전경1.10. 수평시차 기준카메라x4386, 세로/줌은 플레이 카메라를 따른다. 뒤 광원x5526과원경(3126,-400)-(7926,1200)을 같은 원경변환으로 그린다.
- 새 원경/투명중경뿌리는 `assets/terrain/relic-gallery-depth-v1/`에서 불러온다. 전경은 장식23종 중뿌리/잎4종을 재사용하며 일부 면의 주변반사광과 그늘로 부피를 남긴다.
- 원경→뒤 안개/광막→중경뿌리/약한앞안개→실제제단·기둥·바닥·발판→작은기능후광→유물/배우→붙은천장/독립전경순서다. 역광은 전경을 다시 밝히지 않는다.
- `moss_art.py`의 optional tint는 기본255를 보존한다. gallery에서만 바닥/발판/기둥160/188/178, 천장112/145/138을 전달하며, 실제 지형의 기준점/프로필/연결 변환은 유지한다.
- `RelicShrine.draw_light(backlit=True)`는 기존 천장빔 대신 작은 바닥반사와 유물후광만 그린다. 실제 뒤광막은 별도 원경패스에 있다. 획득후 후광은 사라지고 환경광은55%로 남는다.
- 폭6480/바닥0/천장900, 유물5346/100, E획득거리135·획득0.32초와 기둥/발판충돌은 그대로다. 유물·제단은 계수1.0이다.
- `room.gallery_elapsed`를 지정하면 새효과와유물효과의시간을 고정할 수 있다. 일반실행은perf기준이다.

[설계와 실제 화면](../../../docs/relic-gallery-depth.md) · [재현 도구](../../../tools/preview_relic_gallery_depth.py) · [이미지와 프롬프트](../../../assets/terrain/relic-gallery-depth-v1/README.md)

관련16개 검사를 확인했다. `test_relic_gallery_depth.py`의6개는 카메라/표시범위/SDL상태/전경차폐·가시성/수집후잔광/실제픽업계약을 검사한다. 붙은 천장 검사는 독립전경과 분리했다. 기존 출입·체크포인트/사망·공용색조/SDL상태도 통과했다. 최종SDL6상태·단독4층·이동24프레임과 기존제단3장을 갱신했으며 수동전체화면/성능은 미측정이다.

## Related

- [Project Wiki](README.md)
- [초기 동굴](opening-cave.md)
- [전투방 미술](combat-scenery.md)
- [현재 상태](../../02-current-project-state.md)
