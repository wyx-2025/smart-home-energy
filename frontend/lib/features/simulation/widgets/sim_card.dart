/// 模擬面板每一區共用的卡片外框：標題、說明與內容。
library;

import 'package:material_ui/material_ui.dart';

class SimCard extends StatelessWidget {
  const SimCard({
    super.key,
    required this.title,
    required this.icon,
    required this.children,
    this.subtitle,
  });

  final String title;
  final IconData icon;

  /// 標題下方的小字說明（可省略）
  final String? subtitle;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(icon, size: 20),
                const SizedBox(width: 8),
                Text(title, style: textTheme.titleMedium),
              ],
            ),
            if (subtitle case final s?)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(s, style: textTheme.bodySmall),
              ),
            const SizedBox(height: 12),
            ...children,
          ],
        ),
      ),
    );
  }
}
