/// 手動移動住戶（提案 6.4）：只覆蓋到下一筆作息為止。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/models.dart';
import '../../../core/providers.dart';
import '../../../core/widgets/feedback.dart';
import '../../config/location_dropdown.dart';
import 'sim_card.dart';

class ResidentsCard extends ConsumerWidget {
  const ResidentsCard({super.key, required this.state});

  final AppState state;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiClientProvider);
    return SimCard(
      title: '移動住戶',
      icon: Icons.directions_walk,
      subtitle: '選了就立刻移動；到下一筆作息時間會照作息走',
      children: [
        if (state.residents.isEmpty) const Text('沒有住戶'),
        for (final r in state.residents)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: LocationDropdown(
              // 位置一變就換 key，讓下拉選單重新讀取後端的新位置
              key: ValueKey('${r.id}@${r.location}'),
              label: r.name,
              rooms: state.rooms,
              value: r.location,
              onChanged: (loc) =>
                  runApi(context, () => api.moveResident(r.id, loc)),
            ),
          ),
      ],
    );
  }
}
