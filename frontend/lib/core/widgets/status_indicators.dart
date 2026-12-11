/// 標題列右側的模擬時鐘與連線燈（前端計畫第 3 步）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../api/ws_client.dart';
import '../providers.dart';

/// 顯示模擬時間，例如「Day 1 18:30」，暫停時加上暫停圖示。
class ClockDisplay extends ConsumerWidget {
  const ClockDisplay({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final clock = ref.watch(appStateProvider).value?.clock;
    if (clock == null) return const Text('--:--');
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(clock.paused ? Icons.pause_circle_outline : Icons.schedule),
        const SizedBox(width: 6),
        Text(
          clock.paused ? '${clock.text}（暫停）' : clock.text,
          style: Theme.of(context).textTheme.titleMedium,
        ),
      ],
    );
  }
}

/// 連線燈：綠 = 已連線、黃 = 連線中、紅 = 已斷線。
class ConnectionLight extends ConsumerWidget {
  const ConnectionLight({super.key});

  /// 每種狀態的燈號顏色
  static Color colorFor(ConnectionStatus status) => switch (status) {
    ConnectionStatus.connected => Colors.green,
    ConnectionStatus.connecting => Colors.amber,
    ConnectionStatus.disconnected => Colors.red,
  };

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final status =
        ref.watch(connectionStatusProvider).value ??
        ConnectionStatus.connecting;
    return Tooltip(
      message: '後端 ${status.label}',
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.circle, size: 12, color: colorFor(status)),
          const SizedBox(width: 6),
          Text(status.label),
        ],
      ),
    );
  }
}
