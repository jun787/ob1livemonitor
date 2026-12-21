# 專案開發流程

1. 每個新任務先在根目錄用 `./graphify query "主題或符號"` 查詢知識圖譜，再用 `./graphify def handleBytes`、`./graphify callers computeRoR` 或 `./graphify path renderCurve drawChart` 定位相關程式。首次查詢由 uv 自動安裝官方 graphifyy 0.9.132，需 Python 3.11+ 和套件來源連線。查詢前會自動檢查輸入是否變動。
2. 修改前必須開啟實際原始碼，核對定義、呼叫端、事件和 README 驗收規則。圖譜的推論可能有誤，動態回呼也可能漏列。維持唯讀 BLE 行為。
3. 每次修改完成後執行 `./graphify update` 增量更新，查詢受影響的符號並檢查差異，將有變動的 `graphify-out/graph.json` 一起提交。無變更時跳過，只有文件變更時沿用程式節點。README 章節或語意變更時同步維護 `tools/topics.json`，修正失效的符號再執行更新。

僅索引 index.html 內嵌 JavaScript 和 README.md 章節。新增專案來源時同步擴充 tools/knowledge.py 的允許清單與解析方式。禁止全目錄掃描或提交外部依賴、快取、建置產物、憑證、裝置紀錄及其他敏感資料。提交前檢查圖譜內容。
