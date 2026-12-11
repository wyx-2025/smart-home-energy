/// 尚未完成的畫面先顯示的說明卡片（之後的步驟會逐一換成真正的內容）。
library;

import 'package:material_ui/material_ui.dart';

/// 標題 + 「這個畫面之後會有什麼」的條列說明。
class PlaceholderSection extends StatelessWidget {
  const PlaceholderSection({
    super.key,
    required this.title,
    required this.plannedItems,
  });

  final String title;

  /// 之後會加入的內容，每一項一行
  final List<String> plannedItems;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Text(title, style: textTheme.headlineSmall),
        const SizedBox(height: 16),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('之後會加入：', style: textTheme.titleSmall),
                const SizedBox(height: 8),
                for (final item in plannedItems) Text('• $item'),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
