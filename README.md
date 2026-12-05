# RhinoCS ?

在 **Rhino 9 for Mac** 裡玩的四款復古小遊戲。本專案純屬好玩，是一個把 CAD 視圖、向量圖形和像素介面拿來做互動遊戲的個人實驗。

靈感來自 **[mihonder/AutoCAD-CS](https://github.com/mihonder/AutoCAD-CS)** 在 AutoCAD 視圖內實作第一人稱遊戲的構想。RhinoCS ? 是獨立製作的 Rhino 專案，與原作者及 McNeel 無官方關聯。像素素材流程另參考 [agent-sprite-forge](https://github.com/0x0funky/agent-sprite-forge)。

## 遊戲展示

### 電脈突擊

第一人稱團隊對抗。可切換脈衝步槍與離子狙擊槍，也能開鏡和補彈。

![電脈突擊在 Rhino 視圖中移動、開火和使用狙擊鏡](docs/demos/pulse-strike.gif)

### 天星武鬥

在武鬥場中以拳、踢、跳躍與氣彈交手，擊倒對手後以倒地動作收尾。

![天星武鬥的攻防與倒地畫面](docs/demos/astral-duel.gif)

### 疾風方程式

在富士山背景下與三輛對手車競速。右上角小地圖標示四車位置，衝線後可看排名與各圈計時。賽道示意輪廓參考 [WEC 富士站賽事資料](https://dgaddcosprod.blob.core.windows.net/b2c-experience-production/attachments/cm174b40p006o01n8eqpwhtay-rececard-2024-wec-r07-fuji.pdf#page=2)。

![疾風方程式的小地圖、四車競速和第一名完賽畫面](docs/demos/fuji-racing.gif)

### 靈界決戰

以 Rhino Layout 分割雙方的角色視圖和戰報。蓄力、展開結界，再用大絕招決勝。

![靈界決戰的雙視圖、靈力條與大絕招](docs/demos/spirit-showdown.gif)

## 啟動方式

1. 在 **Rhino 9 for Mac** 開啟有透視視圖的空白文件。
2. 在 Rhino 執行 `ScriptEditor`，以 Python 3 開啟並執行 [Rhino_Arcade_Trilogy.py](Rhino_Arcade_Trilogy.py)。
3. 在浮動面板選擇遊戲，按 `Enter` 開始、`R` 重來、`Esc` 離開。

也可將 [Rhino_Arcade_Launcher.py](Rhino_Arcade_Launcher.py) 與主程式放在同一資料夾，執行它來顯示「啟動遊戲」按鈕。

| 遊戲 | 主要操作 |
|---|---|
| 電脈突擊 | `WASD` 移動、滑鼠瞄準、左鍵射擊、右鍵開鏡、`Space` 跳躍、`1`／`2` 換武器、`E` 補彈、`M` 地圖 |
| 天星武鬥 | `A`／`D` 移動、`Z` 出拳、`X` 踢擊、`Space` 跳躍、`C` 蓄力、`V` 防禦、`E` 氣彈 |
| 疾風方程式 | `W` 加速、`S` 煞車、`A`／`D` 轉向、`E` 推進、`Q` 切換駕駛模式、`Tab` 切換視角 |
| 靈界決戰 | 按住 `C` 蓄力、`Z` 發動靈矢、`X` 展開結界、蓄滿後按 `V` 發動大絕招 |

[Rhino_Exhibit_Arena_Vector.py](Rhino_Exhibit_Arena_Vector.py) 是儲存庫最早的單一模式原型。
