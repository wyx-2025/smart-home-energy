/// WebSocket 用戶端：連到後端 /ws，持續接收 StateOut，斷線自動重連（提案 5.2）。
library;

import 'dart:async';
import 'dart:convert';

import 'package:web_socket_channel/web_socket_channel.dart';

import '../models/models.dart';

/// 連線狀態，標題列的連線燈依它變色。
enum ConnectionStatus {
  connecting('連線中'),
  connected('已連線'),
  disconnected('已斷線');

  const ConnectionStatus(this.label);
  final String label;
}

/// 建立 WebSocket 的函式；測試時可以換掉。
typedef WebSocketConnector = WebSocketChannel Function(Uri uri);

class WsClient {
  WsClient(
    this.uri, {
    WebSocketConnector? connector,
    this.retryDelay = const Duration(seconds: 2),
  }) : _connect = connector ?? WebSocketChannel.connect;

  final Uri uri;

  /// 斷線後等多久再重連
  final Duration retryDelay;
  final WebSocketConnector _connect;

  final _states = StreamController<AppState>.broadcast();
  final _statuses = StreamController<ConnectionStatus>.broadcast();

  AppState? _latest;
  ConnectionStatus _status = ConnectionStatus.connecting;
  WebSocketChannel? _channel;
  StreamSubscription<dynamic>? _subscription;
  Timer? _retryTimer;
  bool _disposed = false;

  /// 最近一次收到的狀態（還沒收到時是 null）
  AppState? get latest => _latest;

  ConnectionStatus get status => _status;

  /// 狀態串流。新的訂閱者會先拿到最近一次的狀態，不必等下一次推送。
  Stream<AppState> get states async* {
    if (_latest case final state?) yield state;
    yield* _states.stream;
  }

  /// 連線狀態串流，同樣先給目前的值。
  Stream<ConnectionStatus> get statuses async* {
    yield _status;
    yield* _statuses.stream;
  }

  /// 開始連線。斷線後會自己每隔 [retryDelay] 重試，直到 [dispose]。
  void start() {
    if (_disposed || _channel != null) return;
    _setStatus(ConnectionStatus.connecting);
    final channel = _channel = _connect(uri);
    _subscription = channel.stream.listen(
      _onMessage,
      onError: (Object _) => _onClosed(channel),
      onDone: () => _onClosed(channel),
    );
    // ready 完成 = 握手成功；失敗的話 stream 也會結束，交給 _onClosed 處理
    channel.ready.then((_) {
      if (identical(_channel, channel)) _setStatus(ConnectionStatus.connected);
    }, onError: (Object _) {});
  }

  /// 收到一則訊息：解析成 AppState 並推給訂閱者。
  void _onMessage(dynamic message) {
    final AppState state;
    try {
      state = AppState.fromJson(jsonDecode(message as String) as Json);
    } on Object catch (e) {
      // 格式不符代表前後端版本不一致；記下來但不讓 App 當掉
      _states.addError(FormatException('無法解析後端狀態：$e'));
      return;
    }
    _latest = state;
    if (_status != ConnectionStatus.connected) {
      _setStatus(ConnectionStatus.connected);
    }
    _states.add(state);
  }

  /// 連線中斷：標成斷線，稍後重連。
  void _onClosed(WebSocketChannel channel) {
    if (!identical(_channel, channel)) return; // 舊連線的通知，忽略
    _subscription?.cancel();
    _subscription = null;
    _channel = null;
    if (_disposed) return;
    _setStatus(ConnectionStatus.disconnected);
    _retryTimer?.cancel();
    _retryTimer = Timer(retryDelay, start);
  }

  void _setStatus(ConnectionStatus status) {
    _status = status;
    _statuses.add(status);
  }

  /// 停止重連並關閉連線。
  Future<void> dispose() async {
    _disposed = true;
    _retryTimer?.cancel();
    final channel = _channel;
    _channel = null;
    await _subscription?.cancel();
    await channel?.sink.close();
    await _states.close();
    await _statuses.close();
  }
}
