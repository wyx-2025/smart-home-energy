/// 測試情境：選擇、看說明、載入；以及重置回種子家庭（提案 7 測試情境）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/models.dart';
import '../../../core/providers.dart';
import '../../../core/widgets/confirm_dialog.dart';
import '../../../core/widgets/feedback.dart';
import 'sim_card.dart';

/// 情境清單只要向後端拿一次（內容固定不變）
final scenariosProvider = FutureProvider<List<Scenario>>(
  (ref) => ref.read(apiClientProvider).listScenarios(),
);

class ScenarioCard extends ConsumerStatefulWidget {
  const ScenarioCard({super.key});

  @override
  ConsumerState<ScenarioCard> createState() => _ScenarioCardState();
}

class _ScenarioCardState extends ConsumerState<ScenarioCard> {
  /// 下拉選單選中的情境代號；null = 還沒選，用清單第一個
  String? _selected;

  Future<void> _load(Scenario s) async {
    final api = ref.read(apiClientProvider);
    final ok = await runApi(context, () => api.loadScenario(s.name));
    if (ok != null && mounted) {
      showMessage(context, '已載入「${s.title}」，時鐘已暫停，可用「前進」逐步觀察');
    }
  }

  Future<void> _reset() async {
    final yes = await confirmAction(
      context,
      title: '重置回種子家庭？',
      message: '房間、裝置、住戶與家庭設定都會回到預設值，資料庫裡的修改會被清掉。',
      confirmLabel: '重置',
    );
    if (!yes || !mounted) return;
    final api = ref.read(apiClientProvider);
    final ok = await runApi(context, api.reset);
    if (ok != null && mounted) showMessage(context, '已重置回種子家庭');
  }

  @override
  Widget build(BuildContext context) {
    return SimCard(
      title: '測試情境',
      icon: Icons.science,
      subtitle: '載入情境只改變記憶體中的模擬，不會改資料庫；重置才會',
      children: [
        switch (ref.watch(scenariosProvider)) {
          AsyncData(:final value) when value.isNotEmpty => _picker(value),
          AsyncData() => const Text('後端沒有提供情境'),
          AsyncError(:final error) => Text(
            '無法取得情境清單：$error',
            style: const TextStyle(color: Colors.red),
          ),
          _ => const LinearProgressIndicator(),
        },
        const Divider(height: 32),
        OutlinedButton.icon(
          style: OutlinedButton.styleFrom(foregroundColor: Colors.red),
          icon: const Icon(Icons.restart_alt),
          label: const Text('重置回種子家庭'),
          onPressed: _reset,
        ),
      ],
    );
  }

  /// 下拉選單 + 說明文字 + 載入按鈕
  Widget _picker(List<Scenario> scenarios) {
    final current = scenarios.firstWhere(
      (s) => s.name == _selected,
      orElse: () => scenarios.first,
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        DropdownButtonFormField<String>(
          initialValue: current.name,
          isExpanded: true,
          decoration: const InputDecoration(labelText: '情境'),
          items: [
            for (final s in scenarios)
              DropdownMenuItem(value: s.name, child: Text(s.title)),
          ],
          onChanged: (v) => setState(() => _selected = v),
        ),
        const SizedBox(height: 8),
        Text(current.description),
        const SizedBox(height: 12),
        FilledButton.icon(
          icon: const Icon(Icons.play_circle_outline),
          label: const Text('載入情境'),
          onPressed: () => _load(current),
        ),
      ],
    );
  }
}
