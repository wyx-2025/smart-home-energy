/// 模擬面板（提案 6.6–6.11，給 TA 與開發者測試用）：時鐘、室外溫度、用電、住戶、故障、情境。
library;

import 'dart:math';

import 'package:material_ui/material_ui.dart';

import '../../core/models/models.dart';
import '../../core/widgets/app_state_builder.dart';
import 'widgets/clock_card.dart';
import 'widgets/faults_card.dart';
import 'widgets/outdoor_card.dart';
import 'widgets/power_card.dart';
import 'widgets/residents_card.dart';
import 'widgets/scenario_card.dart';

/// 每張卡片最寬多少；視窗窄時改成填滿
const simCardWidth = 440.0;

class SimulationPage extends StatelessWidget {
  const SimulationPage({super.key});

  @override
  Widget build(BuildContext context) {
    return AppStateBuilder(
      builder: (context, state) => SimulationView(state: state),
    );
  }
}

/// 有資料時的模擬面板內容（測試可以直接給假資料）。
class SimulationView extends StatelessWidget {
  const SimulationView({super.key, required this.state});

  final AppState state;

  @override
  Widget build(BuildContext context) {
    final cards = <Widget>[
      const ScenarioCard(),
      ClockCard(clock: state.clock),
      PowerCard(household: state.household),
      OutdoorCard(household: state.household),
      ResidentsCard(state: state),
      FaultsCard(state: state),
    ];
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Text('模擬面板', style: Theme.of(context).textTheme.headlineSmall),
        const SizedBox(height: 4),
        const Text('測試用操作；結果可以切到「監看」頁觀察。'),
        const SizedBox(height: 16),
        LayoutBuilder(
          builder: (context, constraints) {
            final width = min(simCardWidth, constraints.maxWidth);
            return Wrap(
              spacing: 12,
              runSpacing: 12,
              children: [
                for (final c in cards) SizedBox(width: width, child: c),
              ],
            );
          },
        ),
      ],
    );
  }
}
