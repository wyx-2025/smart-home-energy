/// REST 用戶端：後端每個端點對應一個方法（提案 5.2 REST API）。
///
/// 畫面上的資料一律以 WebSocket 推來的狀態為準；這裡回傳的結果只用來
/// 判斷「成功 / 被拒絕 / 錯誤」並顯示提示。
library;

import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/models.dart';
import 'api_error.dart';

class ApiClient {
  /// [client] 可以換成假的，測試時用來檢查送出的請求。
  ApiClient({required String baseUrl, http.Client? client})
    : _base = Uri.parse(baseUrl),
      _http = client ?? http.Client();

  final Uri _base;
  final http.Client _http;

  /// 關閉底層連線（App 結束時由 provider 呼叫）。
  void close() => _http.close();

  // ---------------------------------------------------------------- 共用

  /// 送出請求並回傳解析後的 JSON；狀態碼不是 2xx 就丟出 [ApiException]。
  Future<Object?> _send(
    String method,
    String path, {
    Object? body,
    Map<String, String>? query,
  }) async {
    final request = http.Request(
      method,
      _base.replace(path: path, queryParameters: query),
    );
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }
    final http.Response response;
    try {
      response = await http.Response.fromStream(await _http.send(request));
    } on http.ClientException catch (e) {
      throw ApiException(0, '無法連線到後端（${_base.origin}）：${e.message}');
    }
    // 用 utf8 解碼，中文錯誤訊息才不會變亂碼
    final text = utf8.decode(response.bodyBytes);
    if (response.statusCode >= 300) {
      throw ApiException.fromResponse(response.statusCode, text);
    }
    return text.isEmpty ? null : jsonDecode(text);
  }

  /// 回傳 StateOut 的端點都經過這裡。
  Future<AppState> _state(String method, String path, {Object? body}) async =>
      AppState.fromJson(await _send(method, path, body: body) as Json);

  // ---------------------------------------------------------------- 監看

  /// GET /api/state：目前完整狀態
  Future<AppState> getState() => _state('GET', '/api/state');

  /// GET /api/notifications：編號大於 [afterId] 的通知
  Future<List<AppNotification>> getNotifications({int afterId = 0}) async =>
      parseList(
        await _send(
          'GET',
          '/api/notifications',
          query: {'after_id': '$afterId'},
        ),
        AppNotification.fromJson,
      );

  /// GET /api/log：決策紀錄，最新的在最前面
  Future<List<LogEntry>> getLog({int limit = 100}) async => parseList(
    await _send('GET', '/api/log', query: {'limit': '$limit'}),
    LogEntry.fromJson,
  );

  // ---------------------------------------------------------------- 設定

  /// PUT /api/household：家庭容量與室外曲線
  Future<AppState> updateHousehold({
    required double capacityKw,
    required double outdoorMinC,
    required double outdoorMaxC,
  }) => _state(
    'PUT',
    '/api/household',
    body: {
      'capacity_kw': capacityKw,
      'outdoor_min_c': outdoorMinC,
      'outdoor_max_c': outdoorMaxC,
    },
  );

  /// PUT /api/rooms/{id}：新增或修改房間
  Future<AppState> putRoom(
    String id, {
    required String name,
    required double targetTempC,
    double heatLeakK = 0.02,
  }) => _state(
    'PUT',
    '/api/rooms/${_seg(id)}',
    body: {
      'name': name,
      'target_temp_c': targetTempC,
      'heat_leak_k': heatLeakK,
    },
  );

  Future<AppState> deleteRoom(String id) =>
      _state('DELETE', '/api/rooms/${_seg(id)}');

  /// PUT /api/devices/{id}：新增或修改裝置規格
  Future<AppState> putDevice(
    String id, {
    required String name,
    required String roomId,
    required String deviceType,
    required DeviceClass deviceClass,
    required List<double> levelPowerKw,
    int priority = 3,
    bool interruptible = true,
    int? runMinutes,
    ClimateMode? climateMode,
    List<double> levelRatesCPerMin = const [],
  }) => _state(
    'PUT',
    '/api/devices/${_seg(id)}',
    body: {
      'name': name,
      'room_id': roomId,
      'device_type': deviceType,
      'device_class': deviceClass.wire,
      'level_power_kw': levelPowerKw,
      'priority': priority,
      'interruptible': interruptible,
      'run_minutes': runMinutes,
      'climate_mode': climateMode?.wire,
      'level_rates_c_per_min': levelRatesCPerMin,
    },
  );

  Future<AppState> deleteDevice(String id) =>
      _state('DELETE', '/api/devices/${_seg(id)}');

  /// PUT /api/residents/{id}：新增或修改住戶（location 只在新增時使用）
  Future<AppState> putResident(
    String id, {
    required String name,
    String? location,
  }) => _state(
    'PUT',
    '/api/residents/${_seg(id)}',
    body: {'name': name, 'location': location},
  );

  Future<AppState> deleteResident(String id) =>
      _state('DELETE', '/api/residents/${_seg(id)}');

  /// PUT /api/residents/{id}/routine：整份取代作息
  Future<AppState> putRoutine(String id, List<RoutineEntry> routine) => _state(
    'PUT',
    '/api/residents/${_seg(id)}/routine',
    body: [for (final entry in routine) entry.toJson()],
  );

  // ---------------------------------------------------------------- 住戶操作

  /// POST /api/devices/{id}/level：開關或調檔位（0 = 關）
  Future<RequestResult> requestLevel(String id, int level) async =>
      RequestResult.fromJson(
        await _send(
          'POST',
          '/api/devices/${_seg(id)}/level',
          body: {'level': level},
        ) as Json,
      );

  /// POST /api/queue/{id}/front：移到佇列最前面
  Future<AppState> queueMoveToFront(String id) =>
      _state('POST', '/api/queue/${_seg(id)}/front');

  /// POST /api/queue/{id}/run-now：立即執行
  Future<RunNowResult> queueRunNow(String id) async => RunNowResult.fromJson(
    await _send('POST', '/api/queue/${_seg(id)}/run-now') as Json,
  );

  /// DELETE /api/queue/{id}：取消排隊
  Future<AppState> queueCancel(String id) =>
      _state('DELETE', '/api/queue/${_seg(id)}');

  /// PUT /api/rooms/{id}/hold：設定保留；[start] 省略 = 立即開始，時間格式 "HH:MM"
  Future<AppState> setHold(
    String roomId, {
    String? start,
    required String end,
  }) => _state(
    'PUT',
    '/api/rooms/${_seg(roomId)}/hold',
    body: {'start': start, 'end': end},
  );

  Future<AppState> cancelHold(String roomId) =>
      _state('DELETE', '/api/rooms/${_seg(roomId)}/hold');

  /// POST /api/schedules：在 [at]（"HH:MM"）啟動裝置
  Future<AppState> addSchedule({
    required String deviceId,
    required String at,
    int level = 1,
  }) => _state(
    'POST',
    '/api/schedules',
    body: {'device_id': deviceId, 'at': at, 'level': level},
  );

  Future<AppState> deleteSchedule(String id) =>
      _state('DELETE', '/api/schedules/${_seg(id)}');

  // ---------------------------------------------------------------- 模擬面板

  Future<AppState> pause() => _state('POST', '/api/sim/pause');

  Future<AppState> resume() => _state('POST', '/api/sim/resume');

  /// 前進 [minutes] 個模擬分鐘（1–1440）
  Future<AppState> step([int minutes = 1]) =>
      _state('POST', '/api/sim/step', body: {'minutes': minutes});

  /// 每秒跑幾個模擬分鐘（0–120）
  Future<AppState> setSpeed(double speed) =>
      _state('PUT', '/api/sim/speed', body: {'speed': speed});

  /// 釘選室外溫度
  Future<AppState> setOutdoor(double tempC) =>
      _state('PUT', '/api/sim/outdoor', body: {'temp_c': tempC});

  /// 恢復每日曲線
  Future<AppState> clearOutdoor() => _state('DELETE', '/api/sim/outdoor');

  /// 把住戶移到某房間；[location] 為 null = 出門
  Future<AppState> moveResident(String id, String? location) => _state(
    'POST',
    '/api/sim/residents/${_seg(id)}/move',
    body: {'location': location},
  );

  Future<AppState> faultDevice(String id) =>
      _state('POST', '/api/sim/devices/${_seg(id)}/fault');

  Future<AppState> repairDevice(String id) =>
      _state('POST', '/api/sim/devices/${_seg(id)}/repair');

  /// 臨時調整容量（不存進資料庫）
  Future<AppState> setCapacity(double capacityKw) =>
      _state('PUT', '/api/sim/capacity', body: {'capacity_kw': capacityKw});

  Future<AppState> setController(bool enabled) =>
      _state('PUT', '/api/sim/controller', body: {'enabled': enabled});

  Future<AppState> resetBreaker() => _state('POST', '/api/sim/breaker/reset');

  Future<List<Scenario>> listScenarios() async =>
      parseList(await _send('GET', '/api/sim/scenarios'), Scenario.fromJson);

  Future<AppState> loadScenario(String name) =>
      _state('POST', '/api/sim/scenarios/${_seg(name)}');

  /// 重置回種子家庭（會清掉資料庫裡的設定）
  Future<AppState> reset() => _state('POST', '/api/sim/reset');
}

/// id 放進網址前先編碼，避免空白或特殊字元造成錯誤。
String _seg(String id) => Uri.encodeComponent(id);
