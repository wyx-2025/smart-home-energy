/// 故障與修復（提案 6.9）：每台裝置一列，顯示狀態與按鈕。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/models.dart';
import '../../../core/providers.dart';
import '../../../core/widgets/feedback.dart';
import '../../../core/widgets/status_chip.dart';
import 'sim_card.dart';

/// 按鈕左右留白小一點，兩個中文字才不會換行
const _compact = EdgeInsets.symmetric(horizontal: 12);

class FaultsCard extends ConsumerWidget {
  const FaultsCard({super.key, required this.state});

  final AppState state;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiClientProvider);
    return SimCard(
      title: '故障與修復',
      icon: Icons.build,
      subtitle: '故障的裝置會停止用電並發出通知；修復後回到關閉',
      children: [
        for (final d in state.devices)
          ListTile(
            dense: true,
            contentPadding: EdgeInsets.zero,
            title: Text(d.name),
            subtitle: Text(state.roomById(d.roomId)?.name ?? d.roomId),
            trailing: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                DeviceStatusChip(status: d.status),
                const SizedBox(width: 8),
                SizedBox(
                  width: 84,
                  child: d.faulted
                      ? FilledButton(
                          style: FilledButton.styleFrom(padding: _compact),
                          onPressed: () =>
                              runApi(context, () => api.repairDevice(d.id)),
                          child: const Text('修復'),
                        )
                      : OutlinedButton(
                          style: OutlinedButton.styleFrom(padding: _compact),
                          onPressed: () =>
                              runApi(context, () => api.faultDevice(d.id)),
                          child: const Text('故障'),
                        ),
                ),
              ],
            ),
          ),
      ],
    );
  }
}
