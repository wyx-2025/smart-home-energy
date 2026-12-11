/// App 本體：主題與路由（提案 5.1 的三個畫面）。
library;

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'core/widgets/app_shell.dart';
import 'features/config/config_page.dart';
import 'features/dashboard/dashboard_page.dart';
import 'features/simulation/simulation_page.dart';

/// 三個畫面的網址，集中放在一起避免打錯字。
abstract final class Routes {
  static const dashboard = '/dashboard';
  static const config = '/config';
  static const simulation = '/simulation';
}

/// 建立路由表。寫成函式，測試時可以拿到一個全新的 router。
GoRouter buildRouter({String initialLocation = Routes.dashboard}) {
  return GoRouter(
    initialLocation: initialLocation,
    routes: [
      // 打開根網址 / 時，自動轉到儀表板
      GoRoute(path: '/', redirect: (context, state) => Routes.dashboard),
      // ShellRoute：三個畫面共用同一個外框（左側導覽列 + 上方標題列），只換中間內容
      ShellRoute(
        builder: (context, state, child) =>
            AppShell(location: state.uri.path, child: child),
        routes: [
          GoRoute(
            path: Routes.dashboard,
            pageBuilder: (context, state) =>
                const NoTransitionPage(child: DashboardPage()),
          ),
          GoRoute(
            path: Routes.config,
            pageBuilder: (context, state) =>
                const NoTransitionPage(child: ConfigPage()),
          ),
          GoRoute(
            path: Routes.simulation,
            pageBuilder: (context, state) =>
                const NoTransitionPage(child: SimulationPage()),
          ),
        ],
      ),
    ],
  );
}

/// 最外層的 Widget：套用主題與路由。
class SmartHomeApp extends StatefulWidget {
  const SmartHomeApp({super.key, this.initialLocation = Routes.dashboard});

  /// 一開始顯示哪個畫面（測試時可以指定）
  final String initialLocation;

  @override
  State<SmartHomeApp> createState() => _SmartHomeAppState();
}

class _SmartHomeAppState extends State<SmartHomeApp> {
  // router 只建立一次，放在 State 裡；如果寫在 build() 裡，每次重畫都會回到首頁
  late final GoRouter _router = buildRouter(
    initialLocation: widget.initialLocation,
  );

  @override
  void dispose() {
    _router.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp.router(
      title: 'Smart Home Energy',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.teal),
        useMaterial3: true,
      ),
      routerConfig: _router,
    );
  }
}
