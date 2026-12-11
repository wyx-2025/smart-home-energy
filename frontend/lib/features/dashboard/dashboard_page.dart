/// 監看儀表板（提案 3 Live monitoring）。內容在前端第 4–6 步完成。
library;

import 'package:material_ui/material_ui.dart';

import '../../core/widgets/placeholder_section.dart';

class DashboardPage extends StatelessWidget {
  const DashboardPage({super.key});

  @override
  Widget build(BuildContext context) {
    return const PlaceholderSection(
      title: '監看儀表板',
      plannedItems: [
        '總用電、容量與警告（第 4 步）',
        '房間溫度與佔用（第 4 步）',
        '裝置狀態與開關、延後佇列（第 5 步）',
        '通知、決策紀錄與用電圖表（第 6 步）',
      ],
    );
  }
}
