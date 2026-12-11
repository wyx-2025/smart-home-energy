/// 室外溫度：釘選固定溫度或恢復每日曲線（提案 6.6）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/form_utils.dart';
import '../../../core/format.dart';
import '../../../core/models/models.dart';
import '../../../core/providers.dart';
import '../../../core/widgets/feedback.dart';
import 'sim_card.dart';

class OutdoorCard extends ConsumerStatefulWidget {
  const OutdoorCard({super.key, required this.household});

  final Household household;

  @override
  ConsumerState<OutdoorCard> createState() => _OutdoorCardState();
}

class _OutdoorCardState extends ConsumerState<OutdoorCard> {
  final _formKey = GlobalKey<FormState>();
  late final _temp = TextEditingController(
    text: formatNumber(
      widget.household.outdoorManualC ?? widget.household.outdoorMaxC,
    ),
  );

  @override
  void dispose() {
    _temp.dispose();
    super.dispose();
  }

  Future<void> _pin() async {
    if (!_formKey.currentState!.validate()) return;
    final api = ref.read(apiClientProvider);
    final value = double.parse(_temp.text);
    final ok = await runApi(context, () => api.setOutdoor(value));
    if (ok != null && mounted) {
      showMessage(context, '室外溫度已釘選在 ${formatTemp(value)}');
    }
  }

  @override
  Widget build(BuildContext context) {
    final h = widget.household;
    final api = ref.read(apiClientProvider);
    final manual = h.outdoorMode == OutdoorMode.manual;
    return SimCard(
      title: '室外溫度',
      icon: Icons.thermostat,
      subtitle: '測試用，不會改到設定頁的每日曲線',
      children: [
        Text('目前 ${formatTemp(h.outdoorTempC)}（${h.outdoorMode.label}）'),
        const SizedBox(height: 8),
        Form(
          key: _formKey,
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: TextFormField(
                  controller: _temp,
                  decoration: const InputDecoration(labelText: '釘選溫度（°C）'),
                  validator: (v) => numberInRange(v, min: -30, max: 50),
                ),
              ),
              const SizedBox(width: 8),
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: FilledButton(onPressed: _pin, child: const Text('釘選')),
              ),
            ],
          ),
        ),
        const SizedBox(height: 8),
        OutlinedButton.icon(
          icon: const Icon(Icons.show_chart),
          label: const Text('恢復每日曲線'),
          // 沒有釘選時這顆按鈕沒有作用，所以停用
          onPressed: manual ? () => runApi(context, api.clearOutdoor) : null,
        ),
      ],
    );
  }
}
