/// 家庭總覽卡：總功率／容量、負載條、室外溫度、控制器與總開關（提案 3 Live monitoring）。
library;

import 'package:material_ui/material_ui.dart';

import '../../../core/format.dart';
import '../../../core/models/models.dart';
import '../../../core/widgets/load_bar.dart';

class HouseholdCard extends StatelessWidget {
  const HouseholdCard({super.key, required this.household});

  final Household household;

  @override
  Widget build(BuildContext context) {
    final h = household;
    final textTheme = Theme.of(context).textTheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('家庭用電', style: textTheme.titleMedium),
            const SizedBox(height: 8),
            // 大字：目前總功率 / 容量（用 Wrap，手機上放不下時自動換行）
            Wrap(
              crossAxisAlignment: WrapCrossAlignment.end,
              children: [
                Text(
                  formatKw(h.totalPowerKw),
                  style: textTheme.headlineMedium?.copyWith(
                    color: LoadBar.colorFor(h.loadRatio),
                  ),
                ),
                const SizedBox(width: 8),
                Padding(
                  padding: const EdgeInsets.only(bottom: 4),
                  child: Text(
                    '/ ${formatKw(h.capacityKw)}（${formatPercent(h.loadRatio)}）',
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            LoadBar(ratio: h.loadRatio),
            const SizedBox(height: 12),
            // 其他資訊用小標籤排成一列，窄螢幕會自動換行
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _InfoChip(
                  icon: Icons.thermostat,
                  label:
                      '室外 ${formatTemp(h.outdoorTempC)}（${h.outdoorMode.label}）',
                ),
                _InfoChip(
                  icon: h.controllerEnabled
                      ? Icons.auto_mode
                      : Icons.do_not_disturb_on_outlined,
                  label: h.controllerEnabled ? '負載控制器：開' : '負載控制器：關',
                ),
                if (h.breakerTripped)
                  const _InfoChip(
                    icon: Icons.power_off,
                    label: '總開關已跳脫',
                    color: Colors.red,
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// 圖示 + 文字的小標籤。
class _InfoChip extends StatelessWidget {
  const _InfoChip({required this.icon, required this.label, this.color});

  final IconData icon;
  final String label;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    return Chip(
      avatar: Icon(icon, size: 18, color: color),
      label: Text(label, style: TextStyle(color: color)),
      visualDensity: VisualDensity.compact,
    );
  }
}
