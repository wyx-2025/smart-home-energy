# 測試用 JSON 樣本

這些檔案是**真的由後端產生**的回應（2026-12-11，後端第 12 步版本；2026-12-13 補上佇列的 queued_at_minute、queued_at_text、waited_minutes），用來確認前端的 fromJson 和後端格式一致。

產生方式：用 FastAPI TestClient 依序

1. `POST /api/sim/scenarios/3_heatwave_washer`（熱浪 + 洗衣機延後）
2. `PUT /api/rooms/bedroom/hold`（臥室保留到 23:00）
3. `POST /api/schedules`（洗碗機 22:30 排程）
4. `POST /api/sim/devices/ac_study/fault`（書房冷氣故障 → 一則通知）
5. `POST /api/sim/step`（前進 5 分鐘）

| 檔案 | 來源 |
|---|---|
| `state.json` | `GET /api/state` |
| `request_result.json` | `POST /api/devices/kettle/level` |
| `log.json` | `GET /api/log?limit=5` |
| `scenarios.json` | `GET /api/sim/scenarios` |

後端的 StateOut 格式改變時，請重新產生這些檔案，前端測試會告訴你哪裡要跟著改。
