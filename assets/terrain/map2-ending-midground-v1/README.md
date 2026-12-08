# 문양 방 중경 잔해

2026-12-08. 내장 ImageGen으로 RelicEscape의 원본 석재 자산을 참고해 두 중경 조형물을 제작했다.

| 게임용 PNG | 크기 | 조형물 |
| --- | --- | --- |
| [fallen-column.png](fallen-column.png) | 1024×424 | 낮은 기둥 밑동과 옆으로 쓰러진 각주 |
| [shattered-statue.png](shattered-statue.png) | 744×768 | 깨진 로브 석상과 석재 받침 |

내장 도구의 RGBA 출력을 투명 여백에 맞춰 자르고 비율을 유지해 축소했다. 배치와 크기는 [문양 방 데이터](../../../data/sections/map2-ending.json)에서 조정한다.

화풍 입력은 프로젝트의 `assets/terrain/map2-lower-midground-v1/broken-pillar.png`와 수정 전 판석 바닥의 SDL 화면이다. `SS-CC-04`의 흐린 뒤 기둥과 가까운 실루엣 분리, `SS-WV-05`의 문양에 시선을 남기는 명암을 후경 및 중경 배치에 참고했다.

## 제작 프롬프트

### 쓰러진 기둥

```text
Use case: stylized-concept. Deliver ONE standalone transparent RGBA scenery sprite for RelicEscape, an original 2D side-scrolling stone fortress game. The two reference images show only the project's original stone material and in-game visual style. Create a new low horizontal pile consisting of a snapped upright square masonry pier stump on a worn rectangular plinth to the left, its long fallen segmented stone shaft angled only slightly down toward the right, and a few distinct block shards around its feet. The design should immediately read as one collapsed architectural column seen broadside; flat, nearly horizontal placement baseline, one compact asymmetric cluster, no perspective vanishing point, believable interlocking masonry and crisp chipped edges. Details should remain readable when the sprite is only 230–340 px wide. Hand-painted two-dimensional game environment texture, subdued slate blue-gray, charcoal in cracks, restrained matte muted cool edge light from upper left. Reference the weathered broad planes, bevels, coarse chips and low contrast of the supplied pillar, without duplicating its shape. Wide crop, about 2.1:1 object aspect, fills most of image on all sides with 5–8% clean transparent padding, fully visible and touching no canvas edge. True transparent background everywhere outside the opaque stone shapes, including all holes; no backdrop, floor texture, cast shadow, lighting haze, gradient background, grid, outlines, text, characters or glow.
```

### 깨진 석상

```text
Use case: stylized-concept. Deliver ONE original isolated transparent RGBA 2D ruined sculpture scenery sprite for RelicEscape, a side-scrolling dark fortress game. References show the project's existing room and stone finish for style and palette only. Depict a heavy stone fragment of an anonymous robed sentinel monument on a cracked low rectangular plinth. The weathered torso and one draped shoulder remain upright at a slight lean, an old diagonal fracture removes the head and upper right arm, and a few large angular fragments lean against the pedestal on one side. Treat it as an abandoned carved object and not a living character. Broad 2D side-on silhouette with slightly visible front planes, subtle repeated folds and indistinct geometric ornament, one contiguous group, a flat common placement line. Moderate compact composition, target roughly 1.3:1 width-to-height of the object, all stones fully inside frame with about 7% padding. Hand-painted cool slate blue-gray stone, coarse fracture planes, hand-painted masonry, desaturated lower contrast and weak cool light from upper left, readable at approximately 200 px wide. No metal, fabric movement, weapon, sharp bright highlights, vegetation, ground plane, shadows outside object, no image background, text or logo. Genuinely transparent background and genuine alpha in gaps between the stone objects.
```
