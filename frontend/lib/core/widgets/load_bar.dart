/// 負載條：總耗電 Σg 佔容量 C 的比例（提案 6.3、6.8）。
library;

import 'package:material_ui/material_ui.dart';

/// 開始顯示橙色的比例，和後端 high_load 警告的門檻相同（Σg ≥ 0.9C）。
const highLoadRatio = 0.9;

class LoadBar extends StatelessWidget {
  const LoadBar({super.key, required this.ratio, this.height = 12});

  /// Σg / C；超過 1 代表超載
  final double ratio;
  final double height;

  /// 依比例決定顏色：< 90% 綠、90–100% 橙、> 100% 紅。
  static Color colorFor(double ratio) {
    if (ratio > 1.0) return Colors.red;
    if (ratio >= highLoadRatio) return Colors.orange;
    return Colors.green;
  }

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(height / 2),
      child: LinearProgressIndicator(
        // 進度條最多畫到滿，超載時用紅色表示
        value: ratio.clamp(0.0, 1.0),
        minHeight: height,
        color: colorFor(ratio),
        backgroundColor: Theme.of(context).colorScheme.surfaceContainerHighest,
      ),
    );
  }
}
