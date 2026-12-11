/// 模擬面板（提案 6.6–6.11，給 TA 與開發者測試用）。內容在前端第 9 步完成。
library;

import 'package:material_ui/material_ui.dart';

import '../../core/widgets/placeholder_section.dart';

class SimulationPage extends StatelessWidget {
  const SimulationPage({super.key});

  @override
  Widget build(BuildContext context) {
    return const PlaceholderSection(
      title: '模擬面板',
      plannedItems: [
        '時鐘：暫停、繼續、前進 N 分鐘、速度',
        '室外溫度、移動住戶、故障與修復',
        '臨時容量、控制器開關、重設總開關',
        '載入 8 個測試情境、重置回種子家庭',
      ],
    );
  }
}
