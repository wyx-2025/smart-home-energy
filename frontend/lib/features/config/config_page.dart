/// 設定頁（提案 3 Household configuration）。內容在前端第 7–8 步完成。
library;

import 'package:material_ui/material_ui.dart';

import '../../core/widgets/placeholder_section.dart';

class ConfigPage extends StatelessWidget {
  const ConfigPage({super.key});

  @override
  Widget build(BuildContext context) {
    return const PlaceholderSection(
      title: '設定',
      plannedItems: [
        '房間與裝置的新增、修改、刪除（第 7 步）',
        '住戶與每日作息（第 8 步）',
        '家庭容量與室外溫度曲線（第 8 步）',
      ],
    );
  }
}
