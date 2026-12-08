# 문양 방 중경 잔해

2026-12-08. 내장 ImageGen으로 RelicEscape의 원본 석재 자산을 참고해 중경 조형물을 제작했다.

| 게임용 PNG | 크기 | 조형물 |
| --- | --- | --- |
| [fallen-column.png](fallen-column.png) | 1024×424 | 낮은 기둥 밑동과 옆으로 쓰러진 각주 |
| [shattered-statue.png](shattered-statue.png) | 744×768 | 깨진 로브 석상과 석재 받침 |
| [fractured-arcade.png](fractured-arcade.png) | 1152×453 | 석재 아치와 무너진 옆 경간 |
| [pillar-fragments.png](pillar-fragments.png) | 768×426 | 기울어진 기둥과 낮은 밑동 |
| [broken-effigy.png](broken-effigy.png) | 768×629 | 무릎과 받침이 남은 좌상과 석상 머리 |

내장 도구의 RGBA 출력을 투명 여백에 맞춰 자르고 비율을 유지해 축소했다. 배치와 크기는 [문양 방 데이터](../../../data/sections/map2-ending.json)에서 조정한다.

화풍 입력은 프로젝트의 `assets/terrain/map2-lower-midground-v1/broken-pillar.png`와 수정 전 판석 바닥의 SDL 화면이다. `SS-CC-04`의 흐린 뒤 기둥과 가까운 실루엣 분리, `SS-WV-05`의 문양에 시선을 남기는 명암을 후경 및 중경 배치에 참고했다.

추가한 아치·기둥 조각·좌상은 이 폴더의 기존 기둥과 석상 PNG를 각각 재질 참고로 사용했다. 할로우 나이트 눈물의 도시 `HK-CT-04`의 반복되는 회랑 구조와 `HK-CT-05`의 안개 속 낮은 대비를 두 줄의 잔해 배치와 명암에 적용했다. [회랑 참고 화면](../../../docs/references/hollow-knight-silksong/images/hk-ct-04.png) · [깊이 참고 화면](../../../docs/references/hollow-knight-silksong/images/hk-ct-05.png)

## 제작 프롬프트

### 쓰러진 기둥

```text
Use case: stylized-concept. Deliver ONE standalone transparent RGBA scenery sprite for RelicEscape, an original 2D side-scrolling stone fortress game. The two reference images show only the project's original stone material and in-game visual style. Create a new low horizontal pile consisting of a snapped upright square masonry pier stump on a worn rectangular plinth to the left, its long fallen segmented stone shaft angled only slightly down toward the right, and a few distinct block shards around its feet. The design should immediately read as one collapsed architectural column seen broadside; flat, nearly horizontal placement baseline, one compact asymmetric cluster, no perspective vanishing point, believable interlocking masonry and crisp chipped edges. Details should remain readable when the sprite is only 230–340 px wide. Hand-painted two-dimensional game environment texture, subdued slate blue-gray, charcoal in cracks, restrained matte muted cool edge light from upper left. Reference the weathered broad planes, bevels, coarse chips and low contrast of the supplied pillar, without duplicating its shape. Wide crop, about 2.1:1 object aspect, fills most of image on all sides with 5–8% clean transparent padding, fully visible and touching no canvas edge. True transparent background everywhere outside the opaque stone shapes, including all holes; no backdrop, floor texture, cast shadow, lighting haze, gradient background, grid, outlines, text, characters or glow.
```

### 깨진 석상

```text
Use case: stylized-concept. Deliver ONE original isolated transparent RGBA 2D ruined sculpture scenery sprite for RelicEscape, a side-scrolling dark fortress game. References show the project's existing room and stone finish for style and palette only. Depict a heavy stone fragment of an anonymous robed sentinel monument on a cracked low rectangular plinth. The weathered torso and one draped shoulder remain upright at a slight lean, an old diagonal fracture removes the head and upper right arm, and a few large angular fragments lean against the pedestal on one side. Treat it as an abandoned carved object and not a living character. Broad 2D side-on silhouette with slightly visible front planes, subtle repeated folds and indistinct geometric ornament, one contiguous group, a flat common placement line. Moderate compact composition, target roughly 1.3:1 width-to-height of the object, all stones fully inside frame with about 7% padding. Hand-painted cool slate blue-gray stone, coarse fracture planes, hand-painted masonry, desaturated lower contrast and weak cool light from upper left, readable at approximately 200 px wide. No metal, fabric movement, weapon, sharp bright highlights, vegetation, ground plane, shadows outside object, no image background, text or logo. Genuinely transparent background and genuine alpha in gaps between the stone objects.
```

### 부서진 아치 열

```text
Use case: stylized-concept. Asset type: one original isolated transparent RGBA scenery sprite for RelicEscape, a 2D side-scrolling fortress game. Input image is a stone finish and palette reference. Create a wide front-on ruined arcade fragment: three mismatched square piers, one broad low semicircular stone arch with clearly empty open space underneath, a partially collapsed neighboring span with a jagged masonry break, and several chipped stepped blocks at the foot. Aim for a low profile 2.4:1 silhouette; protect large holes and asymmetry, details legible when reduced. Uneven ancient slate block courses, worn bevels, dusty blue-gray hand-painted planes, weak cool ambient light and subdued contrast. Flat baseline and broadside game projection, all stone inside the frame. True transparent alpha in the full arch opening and exterior; one cluster, no backdrop or ground, no detached decorative objects, no text, no outlines, no character.
```

### 기둥 밑동과 석재 파편

```text
Use case: stylized-concept. Asset type: one original isolated transparent RGBA scenery sprite for RelicEscape, a 2D side-scrolling fortress game. Input image is a stone material reference. Design a compact mound of broken fortress piers for a distant gallery: a short broad rectangular column stump with irregular top on the right, a narrow column drum tipped steeply left against it, half a carved capital and one fractured square block at the left base, a couple of small angular chips. Make the silhouette visibly unlike the supplied long fallen column. Horizontal roughly 1.6:1, single anchored irregular cluster with negative gaps, strict side view plus restrained visible side planes, flat baseline. Hand-painted cool blue slate stone, weathered low contrast, no strong highlights. True transparent RGBA background and holes; fully contained stones, no solid ground, no shadows outside the silhouette, no text, no other objects.
```

### 부서진 좌상

```text
Use case: stylized-concept. Asset type: one original isolated transparent RGBA scenery sprite for RelicEscape, a 2D side-scrolling fortress game. Input image is a palette and stone finish reference. Create the abandoned lower half of a once-seated stone effigy on a broken square plinth, with two angular draped knee forms and a broken backing that rises on the left. Beside it on the right rests a small detached faceless carved head, tipped low among two fragments. Render unmistakably as carved architecture, with abstract features, thick old fractures, and no living character. Broadside projection with visible bevel planes, silhouette roughly 1.15:1, all stones inside frame, unified flat baseline. Cool slate blue-gray hand-painted stone, restrained desaturated edge light, readable at small size. True transparent RGBA everywhere outside stone. No ground plane, no cast shadow, backdrop, lettering, or frame.
```
