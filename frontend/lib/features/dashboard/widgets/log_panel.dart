/// 決策紀錄：引擎每個自動動作的時間、對象、原因與數值（提案 6.9）。展開時才向後端讀取。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_error.dart';
import '../../../core/models/models.dart';
import '../../../core/providers.dart';

/// 一次讀幾筆
const logLimit = 50;

/// 決策紀錄。每次後端推來新狀態就重新讀取，保持最新；沒人在看時自動釋放。
final logProvider = FutureProvider.autoDispose<List<LogEntry>>((ref) {
  ref.watch(appStateProvider);
  return ref.read(apiClientProvider).getLog(limit: logLimit);
});

class LogPanel extends StatefulWidget {
  const LogPanel({super.key});

  @override
  State<LogPanel> createState() => _LogPanelState();
}

class _LogPanelState extends State<LogPanel> {
  bool _expanded = false;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Column(
        children: [
          ListTile(
            title: const Text('決策紀錄'),
            subtitle: const Text('控制器為什麼降檔、延後、中斷（最新的在上面）'),
            trailing: Icon(_expanded ? Icons.expand_less : Icons.expand_more),
            onTap: () => setState(() => _expanded = !_expanded),
          ),
          // 收起來時不建立 _LogList，也就不會向後端讀取
          if (_expanded) const _LogList(),
        ],
      ),
    );
  }
}

class _LogList extends ConsumerWidget {
  const _LogList();

  /// 數值轉成文字，例如 {"total_kw": 5.45} → "total_kw=5.45"
  static String valuesText(Map<String, Object> values) =>
      values.entries.map((e) => '${e.key}=${e.value}').join(', ');

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final log = ref.watch(logProvider);
    // 重新讀取時先顯示上一次的結果，避免畫面閃爍
    final entries = log.value;
    if (entries == null) {
      if (log.error case final e?) {
        return ListTile(title: Text(e is ApiException ? e.message : '$e'));
      }
      return const Padding(
        padding: EdgeInsets.all(16),
        child: CircularProgressIndicator(),
      );
    }
    if (entries.isEmpty) return const ListTile(title: Text('還沒有紀錄'));
    return Column(
      children: [
        for (final e in entries)
          ListTile(
            dense: true,
            leading: Text(e.timeText),
            title: Text('${e.action} · ${e.target}'),
            subtitle: Text(
              [
                e.cause,
                if (e.values.isNotEmpty) valuesText(e.values),
              ].join('\n'),
            ),
          ),
      ],
    );
  }
}
