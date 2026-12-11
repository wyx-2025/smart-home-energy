/// 三個畫面共用的外框：上方標題列 + 左側導覽列 + 中間內容。
library;

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'status_indicators.dart';

/// 導覽列的一個項目：網址、圖示、文字。
class NavItem {
  const NavItem(this.path, this.icon, this.label);

  final String path;
  final IconData icon;
  final String label;
}

/// 導覽列的三個項目，順序就是畫面上由上到下的順序。
const navItems = [
  NavItem('/dashboard', Icons.dashboard_outlined, '監看'),
  NavItem('/config', Icons.tune, '設定'),
  NavItem('/simulation', Icons.science_outlined, '模擬面板'),
];

/// 視窗比這個窄（手機）時，導覽列改放到畫面下方
const narrowWidth = 700.0;

/// 外框本體。child 是目前網址對應的畫面，由 go_router 的 ShellRoute 傳進來。
class AppShell extends StatelessWidget {
  const AppShell({super.key, required this.location, required this.child});

  /// 目前的網址，用來決定導覽列哪一項要亮起來
  final String location;
  final Widget child;

  /// 目前網址對應到 navItems 的第幾項；找不到就當作第 0 項（儀表板）。
  int get selectedIndex {
    final index = navItems.indexWhere((item) => location.startsWith(item.path));
    return index < 0 ? 0 : index;
  }

  @override
  Widget build(BuildContext context) {
    final narrow = MediaQuery.sizeOf(context).width < narrowWidth;
    void go(int index) => context.go(navItems[index].path);
    return Scaffold(
      appBar: AppBar(
        // 手機寬度放不下名稱，只留時鐘與連線燈
        title: narrow ? null : const Text('Smart Home Energy & Comfort'),
        // 右邊：模擬時鐘與連線燈
        actions: [
          const ClockDisplay(),
          SizedBox(width: narrow ? 8 : 24),
          const ConnectionLight(),
          const SizedBox(width: 16),
        ],
      ),
      body: narrow
          ? child
          : Row(
              children: [
                NavigationRail(
                  selectedIndex: selectedIndex,
                  labelType: NavigationRailLabelType.all,
                  onDestinationSelected: go,
                  destinations: [
                    for (final item in navItems)
                      NavigationRailDestination(
                        icon: Icon(item.icon),
                        label: Text(item.label),
                      ),
                  ],
                ),
                const VerticalDivider(width: 1),
                Expanded(child: child),
              ],
            ),
      bottomNavigationBar: narrow
          ? NavigationBar(
              selectedIndex: selectedIndex,
              onDestinationSelected: go,
              destinations: [
                for (final item in navItems)
                  NavigationDestination(
                    icon: Icon(item.icon),
                    label: item.label,
                  ),
              ],
            )
          : null,
    );
  }
}
