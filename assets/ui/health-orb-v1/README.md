# 체력 구체 이미지 시안

`health-orb-full.png`는 푸른 에너지가 가득 찬 체력 한 칸이고, `health-orb-empty.png`는 피격으로 체력을 잃은 자리의 빈 칸이다. 두 파일은 같은 중심과 눈에 보이는 크기를 사용한 256×256 RGBA PNG다.

게임은 `hud-atlas.png`를 사용한다. 윗줄은 유물 조각 0·1·2개를 표시하는 46×46 유물 구이며, 아랫줄은 순서대로 20×20 찬 칸과 빈 칸이다. 유물 구는 기존 삼등분 문양을 살려 청회색 테두리를 입혔다. 체력 구체는 원본의 푸른색에 동굴 조명의 청록색을 섞어 축소했다.

## 제작 참고

- `SS-UW-01`의 어두운 주변부와 작은 집중광을 충전 상태의 명암에 적용했다.
- `SS-SH-06`의 차가운 암부를 바탕으로 빈 칸의 유리와 테두리 색을 정했다.

## ImageGen 프롬프트

### 찬 칸

Use case: stylized-concept. Create a production-ready raster HUD sprite for the original 2D dark cave adventure RelicEscape. The single icon represents ONE FULL health cell: a perfectly round blue energy orb, a thin graphite/slate glass rim, dark navy at the outer edge, filled with clean saturated sapphire and luminous electric cyan energy, with a broad bright compact core and one sweeping, stylized curved eddy. Graphic hand-painted 2D game-art treatment, clean slightly inked edges, luminous highlights controlled, low detail and excellent 24–32 px readability. Use the visual principle of a compact pool of light surrounded by darkness, tiny internal flecks only if needed. Front-on, symmetrical silhouette, center the one circle exactly, diameter 78% of square frame. True transparent alpha background all around, clean edge, no cast shadow, no external glow, no floating sparks, no mounting ornament, no typography, no other objects. This is a reusable singular sprite, not a scene or HUD mockup.

### 빈 칸

Use case: precise-object-edit. Edit the full blue health-orb sprite into the EMPTY slot of exactly the same glass orb after its stored energy is drained. Preserve the source icon's thin graphite/slate rim, outline, size, camera angle, center, square framing, transparent exterior, antialiasing, and hand-painted game art style. Change the glass interior to a very dark muted charcoal-blue with quiet soft shading and a restrained desaturated slate upper-left glass reflection. Remove every luminous cyan/turquoise color, white-hot core, and swirl completely. The result should look recognizably hollow and powered off at 24–32 px, without any cracks, fragments, runes, symbols, text, exterior glow, or other objects. Keep actual alpha transparency outside the fully visible orb. Output only the singular centered orb sprite.
