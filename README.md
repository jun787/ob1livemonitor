# OB-1 Pro 即時烘焙監測器

> [開啟監測器](https://ob-1-live-monitor-v3.vercel.app/) ｜ [原始版本 V4.2.0](https://github.com/jun787/OB-1-Live-Monitor-v4/commit/fb178b12c09eea246f40c4ec43b6ac51588aed1b) ｜ 唯讀 BLE 監測 ｜ 單檔 HTML
>
> 設備：Orbiter Roaster OB-1 Pro。主要使用環境：iPhone + Bluefy。

## 專案目的

取代原生 App 不便使用的即時監測介面，直接透過 BLE 讀取烘豆機的真實溫度、繪製烘焙曲線及計算 RoR。**本專案只監測，不控制烘豆機。** 不需要後端、帳號登入或雲端資料庫；量測與曲線計算在瀏覽器本機完成。

## 使用說明

1. **入豆前連線。** 開啟手機藍牙，用 iPhone 的 Bluefy 或支援 Web Bluetooth 的桌面瀏覽器開啟上方網址。點左上角 ☰ →「連接烘豆機」，選擇自己的 OB-1 Pro，確認 BT、ET 有更新。烘焙時請保持網頁在前景。
2. **從機器面板入豆。** 網頁偵測到烘焙開始時，會清除預熱曲線並同步機器計時。主畫面顯示豆溫、環境溫、升溫率、火力、風門及滾筒轉速。若未自動開始，可在選單按「手動入豆」從當下起算。
   在曲線上點按或左右拖曳，即可查看最近取樣點的時間、BT、ET、RoR 和事件。放開後保留讀值，點圖外返回即時畫面。查詢期間持續收錄資料。
3. **記錄轉黃與一爆。** 觀察到事件時依序按「標記轉黃」和「標記一爆」。畫面會顯示時間與豆溫，曲線以 Y、FC 標示。未標記顯示「-」。每鍋各限一次，標記後立即鎖定，無法撤銷。下一鍋入豆後重新開放。標記只保存在網頁，若要寫入機器日誌，仍需在面板標記。
4. **下豆後查看結果。** 在機器面板下豆後，網頁會凍結本鍋曲線和統計。若未自動結束，可在選單按「手動下豆」。下一鍋入豆會重置畫面，請先保存需要的紀錄。

## 讀懂監測數據

| 指標 | 如何解讀 |
| --- | --- |
| TP 回溫點 | 入豆後豆溫持平或下降，首次回升前的最後一點為候選，必須低於入豆溫。網頁自行判定。 |
| RoR 升溫率 | 每分鐘的豆溫變化量。可在 ☰ →「曲線與反應量」調整回歸視窗。 |
| CTRI 累積熱反應 | 從 TP 後第一筆達 100°C 的樣本起算，以 100°C 等效秒表示。低於 100°C 或缺失的區間不計。 |
| HTR 高溫占比 | 190°C 以上累積的反應量占總反應量的百分比。 |
| DTR 發展時間比 | 一爆後經過時間除以本鍋總時間。未標記一爆時不推估。 |

曲線下方的 **A、B、C** 依序代表入豆至轉黃、轉黃至一爆、一爆至目前或下豆。各段顯示占總時間的整數百分比和分秒。例如 02:00 轉黃、04:00 一爆、05:00 下豆，會顯示 **A 40% 02:00｜B 40% 02:00｜C 20% 01:00**。漏標轉黃仍可查看 C 段與 DTR。

## 保存紀錄與排除問題

- **匯出完整紀錄** — 開啟 ☰ →「連線診斷與封包」，選擇「分享完整紀錄」或「下載 JSON」。若 Bluefy 無法下載，可用「複製完整紀錄」，或「顯示完整紀錄」後長按全選複製。診斷摘要只抽樣顯示部分封包。
- **關頁前先保存** — 紀錄只在本頁記憶體中，最多保留最近 50,000 筆，包含原始 BLE 資料與本頁操作，可能跨越多鍋。重新整理或關閉頁面會清除紀錄。
- **資料中斷** — 請保留原頁，從選單重新連接同一台機器。中斷區間不補算。若在烘焙途中首次連線，缺少入豆資料，網頁不推估整鍋 CTRI 和 HTR。

## 架構與資料流

```text
OB-1 Pro
  → Web Bluetooth GATT（通知 / 唯讀）
  → handleBytes()
  → OrbiterDecoder.feed()
  → onTemperature() / acceptSample()
  → LiveHistory.add()
  → computeRoR() / advance()
  → renderCurve() / showEvents()
  → 溫度、雙軸曲線、反應量、事件與三段比例
```

單檔中的四個腳本依序為：

| 模組 | 主要程式 | 職責 |
| --- | --- | --- |
| 封包解析 | `OrbiterDecoder` | 緩衝、找幀頭、驗證 checksum、解析溫度 |
| 時間序列／圖表 | `LiveCurve`、`LiveHistory`、`computeRoR`、`drawChart` | 實測資料與雙軸曲線、滑動回歸 |
| BLE 與 UI | `connect`、`handleBytes`、`onTemperature`、`cleanup` | BLE 連線、資料有效性、更新畫面與診斷 |
| 螢幕常亮 | 最後一段獨立 IIFE | Screen Wake Lock 申請、釋放、頁面生命週期管理 |

## BLE 連線（重要：先保持既有可用邏輯）

1. 頁面必須在安全情境中；透過 HTTPS 開啟，並由使用者點擊「連接烘豆機」觸發 `navigator.bluetooth.requestDevice()`。
2. v3 使用 `acceptAllDevices: true`，透過 `optionalServices` 授權候選服務。候選包括 FFE0、FFF0、FF00、FFA0、FF10、FFE5、FFF1、Nordic UART 等；**這些是候選值，不能當作已確認的專屬 UUID。** 診斷欄可補入已知服務 UUID。
3. GATT 連線後列舉服務／特徵（必要時逐一查詢候選服務）；優先訂閱 `notify` / `indicate`，並讀取具備 `read` 權限的特徵。未訂閱通知的可讀特徵每秒輪詢。
4. 每個 characteristic + service 擁有獨立 decoder；切勿把不同特徵的碎片拼成同一封包。
5. 過期資料超過 4 秒時清除即時讀數並顯示警告，不該讓上次溫度或 RoR 冒充即時數值。斷線需清理計時器、通知事件及 GATT。同一頁重連同一台機器會保留進行中的烘焙紀錄，切換裝置會重置曲線。

### Orbiter 一般狀態封包（依 Artisan 實作與實機 CSV 比對）

固定 28 bytes，以下 offset 從 0 起算：

| Offset | 長度 | 用途 |
| --- | --- | --- |
| 0–1 | 2 | Header：`FF FF` |
| 4–5 | 2 | 階段秒數，Uint16 little-endian |
| 6 | 1 | 狀態，C5 為烘焙中，C9 為下豆後 |
| 2 | 1 | 類型：0 溫度封包、1 初始化回覆（不當作溫度） |
| 10–11 | 2 | BT 豆溫 |
| 12–13 | 2 | DT（解析但目前不顯示） |
| 14–15 | 2 | IT（解析但目前不顯示） |
| 16–17 | 2 | ET 環境溫 |
| 22、23、24 | 各 1 | 火力、滾筒轉速、風門設定 |
| 27 | 1 | bytes 2 至 26（含）逐一 XOR checksum |

溫度採 signed Int16、little-endian；現行解碼直接作為 Celsius 值，不再乘除倍率。值 -1 作無效溫度處理。接收可能有分包、合包及雜訊，decoder 必須保留未完成資料並重新同步幀頭；checksum 錯誤不得更新讀數。

**禁止新增或呼叫 `writeValue`、`writeValueWithResponse`、`writeValueWithoutResponse` 等主動控制指令。** 通知訂閱與標準讀取是目前允許的操作。不應加入火力、風門、轉速、加熱、啟停等指令，也不要為了取得資料而盲目寫入特徵。

## 曲線與 RoR

- BT：橘色（#f97316）；ET：灰色（#94a3b8）；RoR：藍色（#3b82f6）。
- 左軸 °C，右軸 °C/min，沿用原曲線繪製器 **10:1** 的垂直比例。
- 自動烘焙以機器秒數計時，忽略重複與倒退的秒數。預熱和手動入豆使用瀏覽器的 performance.now()。
- History 格式：`{t: elapsedSeconds, bt: number|null, et: number|null}`。
- `computeRoR`：最近 N 秒的最小平方法線性回歸斜率 × 60，得到 °C/min。預設 N = 30 秒，可輸入 2–300 秒整數；設定儲存在 localStorage 的 `roast.rorWindowSeconds`。至少兩個有效樣本且跨度 ≥ 0.5 秒才計算；視窗不足會顯示實際跨度。
- 無效 BT 或相鄰樣本間隔 > 4 秒時中斷回歸；曲線同樣不跨資料缺口連線。
- 大字即時 RoR 保留正負號，曲線只繪製非負 RoR。TP 與事件標記不改變 RoR 回歸視窗。
- Y 軸依資料擴展、X 軸隨時間自動延長。現行 RoR 刻度通常上限 60（高溫擴展時可更高），超出畫布會裁切。

## 螢幕常亮

頁面在前景可見時自動呼叫 `navigator.wakeLock.request('screen')`，不需連接烘豆機，也沒有常亮控制列。
- 申請失敗或系統解除鎖定後，從 1 秒開始自動重試，連續失敗時逐步延長至最多 30 秒。一般觸控、點擊、按鍵或視窗重新取得焦點也會觸發補申請。
- 已鎖定或申請中時避免重複申請。切到背景或 pagehide 時停止重試並釋放，回到前景或 pageshow 時重新申請。
- 需要安全連線及瀏覽器支援。iOS、Bluefy 或低耗電模式可能要求使用者互動、拒絕或解除鎖定，無法保證螢幕不休眠。

## 開發與部署

- GitHub：[`jun787/OB-1-Live-Monitor-v3`](https://github.com/jun787/OB-1-Live-Monitor-v3)。
- 原始 v3 為零依賴靜態頁面，不需要 npm install、build script 或後端。
- 桌面可在專案根目錄執行 `python3 -m http.server 8000`，開啟 `http://localhost:8000` 驗證介面與可測功能。手機實機 BLE 測試應以 HTTPS 部署網址開啟。
- Vercel：匯入 **這個獨立 Repository**，Framework Preset 選 Other、Root Directory 為 `./`，無 Build Command，靜態輸出為含 `index.html` 的根目錄。正式 Production URL 必須能直接訪問，不要求帳號登入；Preview URL 若有 Vercel 驗證，不應拿來當 Bluefy 使用網址。
- [同步前的 V3 版本](https://github.com/jun787/OB-1-Live-Monitor-v3/commit/101bbd8) 可從 Git 歷史查看。
- 如果之後改成模組化程式，確保仍可輸出自包含的單檔 HTML 備份，且保持手機 HTTPS 使用方式。

## 給 Codex 的開發規則與驗收

先讀取目前的 `index.html` 再修改；將可正常運作的 BLE 部分視為已驗證基準，不把 UI 重構順手變成協定重寫。

- [ ] 解析合包／分包、正確 checksum，拒絕錯誤或初始化封包。
- [ ] 以模擬線性資料測試 RoR：每秒升溫 0.2°C → 12°C/min；每秒降溫 0.1°C → -6°C/min；無效溫度及資料缺口不應生成錯誤斜率。
- [ ] 連線、斷線、重連、資料失鮮、重置曲線與 RoR 視窗調整正常。
- [ ] 模擬 Wake Lock 成功、拒絕、解除、頁面隱藏及重新顯示。
- [ ] iPhone + Bluefy、HTTPS 正式網址，優先在冷機／未加熱狀態實機確認 BT、ET、曲線、RoR 與螢幕常亮。
- [ ] 任何更新均保持唯讀；不加入控制烘豆機的指令、登入或非必要資料上傳。

## 參考

- [Artisan Orbiter 通訊實作](https://github.com/artisan-roaster-scope/artisan/blob/master/src/artisanlib/orbiter.py)：封包格式參考。
- [使用者原有 Roasting-Curve 專案](https://github.com/jun787/Roasting-Curve)：BT／ET／RoR 雙軸圖表與滑動線性回歸的設計來源。
