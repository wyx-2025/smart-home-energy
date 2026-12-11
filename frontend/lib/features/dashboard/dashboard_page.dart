/// 監看儀表板（提案 3 Live monitoring）：總覽、警告、圖表、房間、裝置、佇列、排程、通知與決策紀錄。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/history.dart';
import '../../core/models/models.dart';
import '../../core/providers.dart';
import '../../core/widgets/feedback.dart';
import 'widgets/device_list.dart';
import 'widgets/history_charts.dart';
import 'widgets/hold_dialog.dart';
import 'widgets/household_card.dart';
import 'widgets/log_panel.dart';
import 'widgets/notifications_panel.dart';
import 'widgets/queue_panel.dart';
import 'widgets/room_card.dart';
import 'widgets/schedule_panel.dart';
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
class DashboardView extends ConsumerWidget {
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
  Widget build(BuildContext context, WidgetRef ref) {
    final textTheme = Theme.of(context).textTheme;
    final api = ref.read(apiClientProvider);
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Text('監看儀表板', style: textTheme.headlineSmall),
        const SizedBox(height: 16),
        HouseholdCard(household: state.household),
        const SizedBox(height: 12),
        WarningsBar(warnings: state.warnings),
        const SizedBox(height: 12),
        HistoryCharts(history: ref.watch(historyProvider), rooms: state.rooms),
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
                onSetHold: () => showDialog<void>(
                  context: context,
                  builder: (_) => HoldDialog(room: room),
                ),
                onCancelHold: () =>
                    runApi(context, () => api.cancelHold(room.id)),
              ),
          ],
        ),
        const SizedBox(height: 24),
        Text('裝置', style: textTheme.titleLarge),
        const SizedBox(height: 8),
        DeviceList(state: state),
        const SizedBox(height: 16),
        QueuePanel(queued: state.queuedDevices),
        const SizedBox(height: 16),
        SchedulePanel(state: state),
        const SizedBox(height: 16),
        NotificationsPanel(notifications: state.notifications),
        const SizedBox(height: 16),
        const LogPanel(),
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
