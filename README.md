# 台股量價篩選器

[![tests](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)

用 Streamlit 做的台股篩選工具，涵蓋上市與上櫃股票，資料來自 Yahoo Finance。

- **圖形比對**：手繪、上傳或選一張預設線圖，在全市場找出收盤價走勢最相似的股票，並把你畫的走勢以虛線疊在 K 線上對照。
- **KD 掃描**：找出最新收盤時 K 值與 D 值最接近的股票。
- **產業熱力圖**：依產業分區，看日／周／月漲跌幅；方塊大小是成交金額，紅漲綠跌。
- **夏普值排行**：依期間與頻率計算全市場夏普值，可下載 CSV。
- **猜漲跌挑戰**：隨機抽一檔股票，看過去 90 個交易日的 K 線，猜 3 個月後漲還是跌。

> **免責聲明**：本專案僅供研究與學習，不構成任何投資建議。資料可能有誤或延遲，使用者應自行判斷並承擔投資風險。

## 畫面

**產業熱力圖**：方塊大小是成交金額，紅漲綠跌，可切換日／周／月與產業。

![產業熱力圖](docs/heatmap.png)

**圖形比對**：畫一條走勢，找出收盤價走勢最相似的股票。

![圖形比對](docs/pattern.png)

**KD 掃描**：K 線、成交量與 KD 指標一起看。

![KD 掃描](docs/kd.png)

**夏普值排行**：全市場依夏普值排名，可下載 CSV。

![夏普值排行](docs/sharpe.png)

## 快速開始

需要 Python 3.11 以上。

```bash
git clone https://github.com/FURFURS1234/tw-stock-screener.git
cd tw-stock-screener
pip install -r requirements.txt
```

**先用模擬資料試用（約 5 秒，不用下載）：**

```bash
python -m twstock.data.demo
streamlit run app.py
```

模擬資料是隨機產生的 60 檔假股票，側邊欄會標示「模擬資料」。

**換成真實資料：**

```bash
python -m twstock.data.updater   # 第一次約需數分鐘；之後每天執行只會補到今天，很快
#   python -m twstock.data.updater --full   # 整個重新下載
streamlit run app.py
```

下載完成後會自動移除模擬資料的標記。資料庫存在 `data/taiwan_stocks_data.pkl`；已有舊資料夾時不必搬檔案，用環境變數指過去即可：

```bash
# Windows PowerShell
$env:TWSTOCK_DATA_DIR = "C:\stock"
```

| 環境變數 | 用途 | 預設 |
|---|---|---|
| `TWSTOCK_DATA_DIR` | 資料庫、產業對照表、快取所在資料夾 | `./data` |
| `TWSTOCK_PRESET_DIR` | 預設線圖（png）資料夾 | `./assets/patterns` |

**產業對照表**：專案已附 `assets/tw_stock_all_merged.csv`（2026-06-25 版，欄位 `code,name,market,industry`）。若 `data/`（或 `TWSTOCK_DATA_DIR`）裡放了同名檔案，會優先使用它。檔案不存在或格式不對時，介面會顯示原因，產業篩選與熱力圖分類自動停用。

### 關於資料

| 資料 | 來源 |
|---|---|
| 股票代號清單 | [臺灣證券交易所 ISIN 公告頁](https://isin.twse.com.tw/isin/C_public.jsp?strMode=2)（上市；上櫃用 `strMode=4`） |
| 股價與成交量（OHLCV） | Yahoo Finance，透過 [yfinance](https://github.com/ranaroussi/yfinance) 下載（已還原權息） |
| 產業對照表 | `assets/tw_stock_all_merged.csv`，作者整理（2026-06-25 版） |


- 真實股價資料**不包含在這個專案內**（檔案很大，也不適合再散布 Yahoo Finance 的資料），請用上面的指令自行下載。
- 資料庫是 pandas pickle 檔。pickle 可以執行任意程式碼，**只讀取你自己產生的檔案**，不要把別人給的 `.pkl` 放進資料夾。
- 資料庫用 pandas 3 存檔時，讀取需要 `pyarrow`（已列在 requirements）。

## 專案結構

```
app.py                  入口：頁面設定、導覽列
twstock/
├── config.py           路徑與常數（可用環境變數覆寫）
├── models.py           Bars / Match / KDHit 資料結構
├── data/
│   ├── store.py        資料庫與產業對照的讀取
│   ├── cache.py        磁碟快取（資料庫更新後自動過期）
│   ├── updater.py      下載真實資料（可獨立執行）
│   └── demo.py         產生模擬資料
├── analysis/           純運算，不依賴 Streamlit，皆有單元測試
│   ├── kd.py           KD 計算與掃描
│   ├── pattern.py      圖片轉走勢、視窗索引、相關係數搜尋
│   ├── sharpe.py       夏普值與排名
│   └── quiz.py         小遊戲的出題與計分
├── ui/                 主題、圖表、卡片等共用元件
└── views/              每個頁面一個檔案
tests/                  pytest
scripts/make_presets.py 產生內建預設線圖
```

分層原則：`analysis/` 與 `data/` 完全不認識 Streamlit，所以可以直接用 pytest 測試（CI 也不必安裝 Streamlit）；Streamlit 專屬的快取與畫面只出現在 `ui/` 與 `views/`。

## 演算法說明

**圖形比對**
1. 圖片二值化，取每個 x 欄筆跡的平均高度，再依實際 x 座標內插成與「比對天數」等長的向量。
2. 全市場每檔股票以滑動視窗取收盤價（每 2 個交易日取一個視窗），每個視窗做 z-score 標準化。
3. 相關係數 = 視窗矩陣 × 圖形向量 ÷ 視窗長度，一次矩陣乘法完成，每檔股票只保留最相似的視窗。
4. 趨勢篩選用視窗結束當天的收盤價與 20/60/100 日均線比較。為了讓短區間也能算 100 日均線，資料會往前多取 160 個日曆天（只用於均線，視窗仍落在你選的區間內）。

只使用收盤價；成交量僅用於顯示。圖上的虛線是用最小平方法把你的圖形縮放到該視窗的價格範圍，也就是相關係數所「看到」的最佳對齊。

**KD**：RSV 取 n 日最高/最低價，K、D 以 1/3 權重平滑，前一日值預設為 50（與台灣看盤軟體一致）。已下市、長期停牌（最新資料比資料庫最新日期落後 7 天以上）、或最近 n 天完全沒有成交的股票會被排除。

**夏普值**：年化報酬 = 每期平均報酬 × 一年期數；年化波動 = 期間標準差 × √一年期數；夏普值 = (年化報酬 − 無風險利率) ÷ 年化波動。
限制：股票池只含目前仍在資料庫的股票（倖存者偏差）；區間短、頻率低時誤差大。

**猜漲跌**：出題時間點至少在 6 個月前，答案是 63 個交易日後的收盤價是否高於出題日收盤價。題目與答案的資料完全不重疊。價格為還原股價。

## 測試

```bash
pip install -r requirements-dev.txt
pytest
```

測試涵蓋 KD（與逐日迴圈的教科書算法對照）、夏普值、圖形比對、趨勢篩選、快取過期、小遊戲出題與計分，以及模擬資料能跑完所有功能。

## 疑難排解

- **手繪畫布無法載入**：`streamlit-drawable-canvas` 與部分新版 Streamlit 不相容。圖形比對頁會顯示警告，仍可使用「預設圖形」與「上傳圖片」。
- **更新資料時憑證錯誤**：證交所網站的憑證在部分環境驗證失敗，更新腳本只會針對該網址改用不驗證模式，其他連線仍會驗證。
- **更新資料後看到舊結果**：資料庫與快取都以檔案修改時間判斷是否過期，重新整理頁面即可；也可以在側邊欄的「快取管理」手動清除。

## 授權

以 [MIT License](LICENSE) 釋出。股價資料的使用須遵守 Yahoo Finance 與證交所各自的條款。
"# tw-stock-screener" 
