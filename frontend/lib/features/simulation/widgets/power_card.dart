/// 用電測試：臨時容量、負載控制器開關、重設總開關（提案 6.3、6.10）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/form_utils.dart';
import '../../../core/format.dart';
import '../../../core/models/models.dart';
import '../../../core/providers.dart';
import '../../../core/widgets/feedback.dart';
import 'sim_card.dart';

class PowerCard extends ConsumerStatefulWidget {
  const PowerCard({super.key, required this.household});

  final Household household;

  @override
  ConsumerState<PowerCard> createState() => _PowerCardState();
}

class _PowerCardState extends ConsumerState<PowerCard> {
  final _formKey = GlobalKey<FormState>();
  late final _capacity = TextEditingController(
    text: formatNumber(widget.household.capacityKw),
  );

  @override
  void dispose() {
    _capacity.dispose();
    super.dispose();
  }

  Future<void> _applyCapacity() async {
    if (!_formKey.currentState!.validate()) return;
    final api = ref.read(apiClientProvider);
    final value = double.parse(_capacity.text);
    final ok = await runApi(context, () => api.setCapacity(value));
    if (ok != null && mounted) {
      showMessage(context, '容量暫時改為 ${formatKw(value)}');
    }
  }

  @override
  Widget build(BuildContext context) {
    final h = widget.household;
    final api = ref.read(apiClientProvider);
    return SimCard(
      title: '用電與控制器',
      icon: Icons.bolt,
      subtitle: '臨時容量不會存進資料庫；要永久修改請到設定頁',
      children: [
        Text('目前用電 ${formatKw(h.totalPowerKw)} / 容量 ${formatKw(h.capacityKw)}'),
        const SizedBox(height: 8),
        Form(
          key: _formKey,
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: TextFormField(
                  controller: _capacity,
                  decoration: const InputDecoration(labelText: '臨時容量（kW）'),
                  validator: (v) {
                    final basic = numberInRange(v);
                    if (basic != null) return basic;
                    return double.parse(v!) <= 0 ? '必須大於 0' : null;
                  },
                ),
              ),
              const SizedBox(width: 8),
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: FilledButton(
                  onPressed: _applyCapacity,
                  child: const Text('套用'),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 8),
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: const Text('負載控制器'),
          subtitle: Text(
            h.controllerEnabled ? '開啟：超載前會排隊或降檔' : '關閉（比較模式）：超載會跳總開關',
          ),
          value: h.controllerEnabled,
          onChanged: (v) => runApi(context, () => api.setController(v)),
        ),
        Row(
          children: [
            Icon(
              h.breakerTripped ? Icons.power_off : Icons.power,
              color: h.breakerTripped ? Colors.red : Colors.green,
            ),
            const SizedBox(width: 8),
            Expanded(child: Text(h.breakerTripped ? '總開關已跳脫，全屋斷電' : '總開關正常')),
            OutlinedButton(
              // 只有跳脫時才需要重設
              onPressed: h.breakerTripped
                  ? () => runApi(context, api.resetBreaker)
                  : null,
              child: const Text('重設總開關'),
            ),
          ],
        ),
      ],
    );
  }
}
