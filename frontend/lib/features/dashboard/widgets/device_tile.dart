/// 裝置列表的一列：狀態、檔位、耗電與開關（提案 3 resident actions、6.2）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/format.dart';
import '../../../core/models/models.dart';
import '../../../core/providers.dart';
import '../../../core/widgets/feedback.dart';
import '../../../core/widgets/status_chip.dart';

class DeviceTile extends ConsumerWidget {
  const DeviceTile({super.key, required this.device});

  final Device device;

  /// 第二行的說明文字：類別、檔位、耗電、剩餘時間等。
  static String detailText(Device d) {
    final parts = <String>[d.deviceClass.label];
    if (d.climateMode case final mode?) parts.add(mode.label);
    if (d.isComfort || d.hasLevels) {
      parts.add('想要 ${d.desiredLevel} 檔／批准 ${d.grantedLevel} 檔');
    }
    parts.add(formatKw(d.powerKw));
    if (d.remainingMinutes case final m?) parts.add('剩 $m 分鐘');
    if (d.queuePosition case final p?) parts.add('佇列第 $p 位');
    return parts.join(' · ');
  }

  /// 開關目前是否為「開」：舒適型看恆溫器是否啟用，其他看是否想要運轉。
  static bool isOn(Device d) => d.isComfort ? d.enabled : d.desiredLevel > 0;

  /// 送出開關 / 檔位請求，並依結果提示使用者。
  Future<void> request(BuildContext context, WidgetRef ref, int level) async {
    final api = ref.read(apiClientProvider);
    final result = await runApi(
      context,
      () => api.requestLevel(device.id, level),
    );
    if (result == null || !context.mounted) return;
    if (result.breakerTripped) {
      showMessage(
        context,
        '${device.name} 讓用電超過容量，總開關跳脫、全屋斷電；請到模擬面板重設',
        error: true,
      );
    } else if (result.refused) {
      showMessage(context, '${device.name} 被拒絕：容量不足', error: true);
    } else if (result.queued) {
      showMessage(context, '${device.name} 容量不足，已加入延後佇列');
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final d = device;
    return ListTile(
      // 固定寬度，讓每一列的名稱對齊
      leading: SizedBox(
        width: 72,
        child: Center(child: DeviceStatusChip(status: d.status)),
      ),
      title: Text(d.name),
      subtitle: Text(detailText(d)),
      trailing: _control(context, ref),
    );
  }

  /// 右側的控制項。
  Widget _control(BuildContext context, WidgetRef ref) {
    final d = device;
    if (d.deviceClass == DeviceClass.essential) {
      return const Tooltip(message: '必要負載，永遠開著', child: Icon(Icons.lock));
    }
    if (d.faulted) {
      return const Tooltip(
        message: '故障中，請到模擬面板修復',
        child: Icon(Icons.build, color: Colors.red),
      );
    }
    // 有多個檔位、而且是定時型裝置：關著的時候用選單挑檔位啟動
    if (!d.isComfort && d.hasLevels && !isOn(d)) {
      return PopupMenuButton<int>(
        tooltip: '選擇檔位啟動',
        icon: const Icon(Icons.play_arrow),
        onSelected: (level) => request(context, ref, level),
        itemBuilder: (_) => [
          for (var level = 1; level <= d.maxLevel; level++)
            PopupMenuItem(
              value: level,
              child: Text('第 $level 檔（${formatKw(d.levelPowerKw[level - 1])}）'),
            ),
        ],
      );
    }
    return Switch(
      value: isOn(d),
      onChanged: (on) => request(context, ref, on ? 1 : 0),
    );
  }
}
