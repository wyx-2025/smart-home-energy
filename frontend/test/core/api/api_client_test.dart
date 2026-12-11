// 前端第 3 步：ApiClient 送出正確的請求，並把錯誤轉成 ApiException。

import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:smart_home_frontend/core/api/api_client.dart';
import 'package:smart_home_frontend/core/api/api_error.dart';
import 'package:smart_home_frontend/core/models/models.dart';

import '../../fixture.dart';

/// 記下最後一個請求，並回傳指定的回應。
class Recorder {
  http.Request? last;

  ApiClient client({int status = 200, String? body}) => ApiClient(
    baseUrl: 'http://backend.test:8000',
    client: MockClient((request) async {
      last = request;
      return http.Response.bytes(
        utf8.encode(body ?? stateFixtureText()),
        status,
        headers: {'content-type': 'application/json'},
      );
    }),
  );

  Object? get jsonBody => jsonDecode(last!.body);
}

void main() {
  late Recorder rec;
  setUp(() => rec = Recorder());

  test('getState：GET /api/state 並解析成 AppState', () async {
    final state = await rec.client().getState();
    expect(rec.last!.method, 'GET');
    expect(rec.last!.url.toString(), 'http://backend.test:8000/api/state');
    expect(state.clock.text, 'Day 1 13:05');
  });

  test('requestLevel：POST level，回傳 RequestResult', () async {
    final api = rec.client(
      body:
          '{"device_id":"kettle","accepted":false,"granted_level":0,'
          '"queued":false,"refused":true}',
    );
    final result = await api.requestLevel('kettle', 1);
    expect(rec.last!.method, 'POST');
    expect(rec.last!.url.path, '/api/devices/kettle/level');
    expect(rec.last!.headers['Content-Type'], 'application/json');
    expect(rec.jsonBody, {'level': 1});
    expect(result.refused, isTrue);
  });

  test('putDevice：enum 送出後端的字串', () async {
    await rec.client().putDevice(
      'ac_den',
      name: 'Den AC',
      roomId: 'study',
      deviceType: 'air_conditioner',
      deviceClass: DeviceClass.comfort,
      levelPowerKw: [0.8, 1.4],
      climateMode: ClimateMode.cooling,
      levelRatesCPerMin: [0.1, 0.2],
    );
    expect(rec.last!.method, 'PUT');
    expect(rec.last!.url.path, '/api/devices/ac_den');
    expect(rec.jsonBody, {
      'name': 'Den AC',
      'room_id': 'study',
      'device_type': 'air_conditioner',
      'device_class': 'comfort',
      'level_power_kw': [0.8, 1.4],
      'priority': 3,
      'interruptible': true,
      'run_minutes': null,
      'climate_mode': 'cooling',
      'level_rates_c_per_min': [0.1, 0.2],
    });
  });

  test('putRoutine：送出作息陣列', () async {
    await rec.client().putRoutine('alex', const [
      RoutineEntry(time: '07:00', location: 'kitchen'),
      RoutineEntry(time: '08:30', location: null),
    ]);
    expect(rec.last!.url.path, '/api/residents/alex/routine');
    expect(rec.jsonBody, [
      {'time': '07:00', 'location': 'kitchen'},
      {'time': '08:30', 'location': null},
    ]);
  });

  test('模擬面板：step、moveResident、loadScenario 的路徑與 body', () async {
    final api = rec.client();
    await api.step(10);
    expect(rec.last!.url.path, '/api/sim/step');
    expect(rec.jsonBody, {'minutes': 10});

    await api.moveResident('sam', null);
    expect(rec.last!.url.path, '/api/sim/residents/sam/move');
    expect(rec.jsonBody, {'location': null});

    await api.loadScenario('3_heatwave_washer');
    expect(rec.last!.method, 'POST');
    expect(rec.last!.url.path, '/api/sim/scenarios/3_heatwave_washer');
  });

  test('getLog 帶 query 參數', () async {
    await rec.client(body: '[]').getLog(limit: 5);
    expect(rec.last!.url.query, 'limit=5');
  });

  test('id 會被編碼', () async {
    await rec.client().deleteRoom('guest room');
    expect(rec.last!.url.path, '/api/rooms/guest%20room');
  });

  group('錯誤', () {
    test('400：detail 是中文訊息', () async {
      final api = rec.client(
        status: 400,
        body: '{"detail":"目標溫度必須介於 16–30 °C"}',
      );
      await expectLater(
        api.putRoom('living', name: 'Living', targetTempC: 35),
        throwsA(
          isA<ApiException>()
              .having((e) => e.statusCode, 'statusCode', 400)
              .having((e) => e.message, 'message', '目標溫度必須介於 16–30 °C'),
        ),
      );
    });

    test('404：isNotFound', () async {
      final api = rec.client(status: 404, body: '{"detail":"找不到裝置 tv"}');
      await expectLater(
        api.faultDevice('tv'),
        throwsA(
          isA<ApiException>().having((e) => e.isNotFound, 'isNotFound', true),
        ),
      );
    });

    test('422：把每個欄位的錯誤串起來', () async {
      final api = rec.client(
        status: 422,
        body:
            '{"detail":[{"loc":["body","minutes"],'
            '"msg":"Input should be less than or equal to 1440"}]}',
      );
      await expectLater(
        api.step(5000),
        throwsA(
          isA<ApiException>().having(
            (e) => e.message,
            'message',
            'minutes: Input should be less than or equal to 1440',
          ),
        ),
      );
    });

    test('連不上後端：statusCode 0', () async {
      final api = ApiClient(
        baseUrl: 'http://backend.test:8000',
        client: MockClient((_) => throw http.ClientException('refused')),
      );
      await expectLater(
        api.getState(),
        throwsA(
          isA<ApiException>().having((e) => e.isNetwork, 'isNetwork', true),
        ),
      );
    });
  });
}
