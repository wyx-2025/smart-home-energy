/// 監看儀表板（提案 3 Live monitoring）。第 4 步：總覽、警告、房間；第 5–6 步再加入裝置、通知與圖表。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/models/models.dart';
import '../../core/providers.dart';
import 'widgets/household_card.dart';
import 'widgets/room_card.dart';
import 'widgets/warnings_bar.dart';

class DashboardPage extends ConsumerWidget {
  const DashboardPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // AsyncValue 有三種情況：還在等第一筆資料、出錯、有資料
    return switch (ref.watch(appStateProvider)) {
      AsyncData(:final value) => DashboardView(state: value),
      AsyncError(:final error) => _Message(
        icon: Icons.error_outline,
        text: '無法顯示後端狀態：$error',
      ),
      _ => const _Message(
        icon: Icons.hourglass_empty,
        text: '等待後端資料…\n請確認後端已啟動（uv run uvicorn app.main:app --reload）',
        loading: true,
      ),
    };
  }
}

/// 有資料時的儀表板內容。獨立成一個 Widget，測試時可以直接給假資料。
class DashboardView extends StatelessWidget {
  const DashboardView({super.key, required this.state});

  final AppState state;

  /// 某個房間所有裝置目前的耗電總和
  double roomPowerKw(String roomId) =>
      state.devicesInRoom(roomId).fold(0.0, (sum, d) => sum + d.powerKw);

  /// 某個房間的住戶名字
  List<String> residentNames(Room room) => [
    for (final id in room.residentIds) state.residentById(id)?.name ?? id,
  ];

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Text('監看儀表板', style: textTheme.headlineSmall),
        const SizedBox(height: 16),
        HouseholdCard(household: state.household),
        const SizedBox(height: 12),
        WarningsBar(warnings: state.warnings),
        const SizedBox(height: 24),
        Text('房間', style: textTheme.titleLarge),
        const SizedBox(height: 8),
        Wrap(
          spacing: 12,
          runSpacing: 12,
          children: [
            for (final room in state.rooms)
              RoomCard(
                room: room,
                residentNames: residentNames(room),
                powerKw: roomPowerKw(room.id),
                hasClimateDevice: state
                    .devicesInRoom(room.id)
                    .any((d) => d.isComfort),
              ),
          ],
        ),
        const SizedBox(height: 24),
        Card(
          child: ListTile(
            leading: const Icon(Icons.construction),
            title: const Text('之後會加入'),
            subtitle: const Text('裝置狀態與開關、延後佇列（第 5 步）；通知、決策紀錄與用電圖表（第 6 步）'),
          ),
        ),
      ],
    );
  }
}

/// 置中的提示訊息（等待中或錯誤）。
class _Message extends StatelessWidget {
  const _Message({
    required this.icon,
    required this.text,
    this.loading = false,
  });

  final IconData icon;
  final String text;
  final bool loading;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (loading)
            const CircularProgressIndicator()
          else
            Icon(icon, size: 48),
          const SizedBox(height: 16),
          Text(text, textAlign: TextAlign.center),
        ],
      ),
    );
  }
}
