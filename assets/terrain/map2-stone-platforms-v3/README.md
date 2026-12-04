# 맵 2 성채의 석재 발판

이 폴더는 이전 시안을 보관한다. 현재 상승로는 [발판 여섯 형태](../map2-platform-forms-v4/README.md)를 사용한다.

A 입구홀의 청회색 바닥과 석벽을 참고해, 성채 바닥 일부가 상승로 쪽으로 이어진 듯한 석재 발판을 만들었다. 넓은 돌을 엇갈려 쌓은 몸체, 얇게 빛을 받는 윗면, 깎인 밑면을 한 이미지에 그렸다. 길게 이어지는 밑돌, 왼쪽으로 물린 턱, 오른쪽에 짧게 남은 돌출부로 아랫면 윤곽을 달리했다.

게임에서는 발판 비율과 배치에 맞는 이미지 한 장을 골라 그린다. 원본 이미지의 위쪽 240행이 충돌 몸체를 채우며, 아래 32행에는 아랫면 장식과 투명한 여백을 담았다. 실제로 밟는 윗면과 벽점프하는 옆면은 충돌 경계에 맞춘다.

| 게임용 이미지 | 크기 | 원화 |
| --- | --- | --- |
| `platform-wide.png` | 1320×272 | [길게 이어지는 밑돌](platform-wide-source.png) |
| `platform-compact.png` | 768×272 | [왼쪽으로 물린 턱](platform-compact-source.png) |
| `platform-compact-ledge.png` | 768×272 | [오른쪽 돌출부](platform-compact-ledge-source.png) |

내장 ImageGen에 RelicEscape의 [A 입구홀 화면](../../../docs/map2-a-entrance-hall.png)을 입력해 발판 원형을 만든 뒤 아랫면을 변형했다. `HK-CT-05`에서 가까운 지형의 선명한 윤곽과 낮은 대비의 후경을 구분하는 방식을 참고했다. [생성 지시문](imagegen-prompts.txt) · [게임 화면과 벽점프 검수](../../../docs/map2-blockout-implementation.md#성채-석재-발판과-벽점프-동선)
