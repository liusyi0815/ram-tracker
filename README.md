# 記憶體行情

追蹤台灣記憶體售價的網站：依產品畫價格趨勢、比較規格、換算理論性能。
只需要 Python 3.11 以上，不用安裝任何套件。

## 使用

雙擊 `start.bat`，或執行：

```powershell
python app.py            # 開網站 http://localhost:8000，並每 12 小時自動抓價
python app.py crawl      # 只抓一次今天的價格（可交給 Windows 工作排程器）
python app.py backfill   # 從網際網路檔案館回補 2025 年起的原價屋歷史價，中斷後可重跑續傳
python app.py rebuild    # 改過解析規則後，用已下載的存檔重新匯入歷史
python app.py export     # 匯出靜態網站到 site/（可放 GitHub Pages）
python app.py dump       # 把資料庫存成 store/ 的純文字檔（給 Git 用）
python app.py load       # 從 store/ 還原到空的資料庫
python -m unittest       # 測試
```

## 每日排程

Windows 工作排程器的 `RamPriceTracker` 每天 12:00 執行 `pythonw app.py crawl`，網站沒開也會記錄。
電腦當時關機或睡眠，會在之後可用時補跑；需要登入 Windows 並連上網路。結果寫在 `data/crawl.log`。
工作記住的是資料夾的完整路徑，搬動資料夾後要重新設定。

```powershell
Start-ScheduledTask RamPriceTracker                       # 立刻跑一次
Get-ScheduledTaskInfo RamPriceTracker                     # 上次結果（0 = 成功）與下次時間
Unregister-ScheduledTask RamPriceTracker -Confirm:$false  # 移除排程
```

## 結構

| 檔案 | 用途 |
|---|---|
| `ramtracker/crawler.py` | 價格來源與歷史回補。新增商店就加一個函式到 `SOURCES` |
| `ramtracker/parser.py` | 從商品標題與型號解析規格 |
| `ramtracker/db.py` | SQLite，把不同寫法的標題歸到同一產品 |
| `ramtracker/server.py` | API 與排程；`SEGMENTS` 是總覽頁追蹤的規格 |
| `static/` | 前端 |
| `data/` | 價格資料庫與下載的存檔 |

## 靜態版

`site/` 不需要伺服器，也沒有「更新價格」按鈕；內容停在匯出當下，抓完新價格要再執行一次 `export`。
直接雙擊 `site/index.html` 會被瀏覽器擋下，本機預覽請執行 `python -m http.server 8001 -d site`。

## GitHub 自動更新

`.github/workflows/update.yml` 每天台灣時間約 12:17 執行：從 `store/` 還原紀錄 → 抓價 → 存回 `store/` → 發布到 GitHub Pages。
本資料夾就是專案根目錄。第一次設定：

1. 執行 `python app.py dump`，把現有歷史寫進 `store/`。
2. 上傳到 GitHub 的公開專案（免費帳號的 Pages 需要公開）。`data/` 與 `site/` 不會上傳。
3. 專案的 Settings → Pages → Source 選 **GitHub Actions**。
4. Actions 頁面選「每日抓價並更新網站」→ Run workflow，手動試跑一次。

一家店失敗時，另一家的價格仍會保存並發布，但該次執行會標成失敗，方便你發現。
雲端與本機的資料庫各自獨立：雲端抓的價格在 `store/`，本機排程抓的在 `data/`，不會互相同步。

## 資料限制

- 規格來自商店標題與型號，標題沒寫的就不會有；性能是換算的理論值，不是跑分。
- PChome 用的是網站自己的搜尋 API，沒有公開文件，改版時可能失效。每個關鍵字只抓前 15 頁。
- 同一產品在兩家店的標題若缺少型號或 CL，會分成兩個產品。
- 預設只有本機能連線。要公開上線或商業使用前，請先確認兩家商店的使用條款。
