/// 設定頁「家庭」分頁：容量與室外溫度曲線（提案 6.3、6.6）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api/api_error.dart';
import '../../core/form_utils.dart';
import '../../core/models/models.dart';
import '../../core/providers.dart';
import '../../core/widgets/feedback.dart';

class HouseholdTab extends ConsumerStatefulWidget {
  const HouseholdTab({super.key, required this.household});

  final Household household;

  @override
  ConsumerState<HouseholdTab> createState() => _HouseholdTabState();
}

class _HouseholdTabState extends ConsumerState<HouseholdTab> {
  final _formKey = GlobalKey<FormState>();
  // 只在第一次建立時填入目前的值；之後狀態更新不會蓋掉使用者正在輸入的內容
  late final _capacity = TextEditingController(
    text: formatNumber(widget.household.capacityKw),
  );
  late final _min = TextEditingController(
    text: formatNumber(widget.household.outdoorMinC),
  );
  late final _max = TextEditingController(
    text: formatNumber(widget.household.outdoorMaxC),
  );
  String? _error;
  bool _saving = false;

  @override
  void dispose() {
    _capacity.dispose();
    _min.dispose();
    _max.dispose();
    super.dispose();
  }

  /// 最高溫不可低於最低溫
  String? _validateMax(String? v) {
    final basic = numberInRange(v, min: -30, max: 50);
    if (basic != null) return basic;
    final lo = double.tryParse(_min.text);
    return (lo != null && double.parse(v!) < lo) ? '不可低於最低溫' : null;
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref
          .read(apiClientProvider)
          .updateHousehold(
            capacityKw: double.parse(_capacity.text),
            outdoorMinC: double.parse(_min.text),
            outdoorMaxC: double.parse(_max.text),
          );
      if (mounted) showMessage(context, '已儲存家庭設定');
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      '家庭設定',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    TextFormField(
                      controller: _capacity,
                      decoration: const InputDecoration(
                        labelText: '用電容量 C（kW）',
                        helperText: '所有裝置同時用電不能超過這個值',
                      ),
                      validator: (v) {
                        final basic = numberInRange(v);
                        if (basic != null) return basic;
                        return double.parse(v!) <= 0 ? '必須大於 0' : null;
                      },
                    ),
                    TextFormField(
                      controller: _min,
                      decoration: const InputDecoration(
                        labelText: '室外最低溫（°C）',
                        helperText: '每日曲線在凌晨 2 點的溫度（最低點）',
                      ),
                      validator: (v) => numberInRange(v, min: -30, max: 50),
                    ),
                    TextFormField(
                      controller: _max,
                      decoration: const InputDecoration(
                        labelText: '室外最高溫（°C）',
                        helperText: '每日曲線在下午 2 點的溫度（最高點）',
                      ),
                      validator: _validateMax,
                    ),
                    const SizedBox(height: 16),
                    const Text(
                      '這裡的設定會存進資料庫。模擬面板的「臨時容量」和「釘選室外溫度」只是測試用，不會改到這裡。',
                      style: TextStyle(fontSize: 12),
                    ),
                    if (_error case final e?)
                      Padding(
                        padding: const EdgeInsets.only(top: 12),
                        child: Text(
                          e,
                          style: const TextStyle(color: Colors.red),
                        ),
                      ),
                    const SizedBox(height: 16),
                    FilledButton(
                      onPressed: _saving ? null : _save,
                      child: const Text('儲存'),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }
}
