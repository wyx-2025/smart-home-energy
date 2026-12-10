"""模擬引擎：純 Python，不可 import FastAPI、資料庫或 app.api 等 Web 層模組。

輸入是指令與 tick，輸出是新的狀態與事件，因此可以直接用 pytest 驗證，
且相同輸入一定得到相同結果（提案 6.1）。
"""
