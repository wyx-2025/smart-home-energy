/// 設定頁（提案 3 Household configuration）：房間、裝置、住戶、家庭四個分頁。
library;

import 'package:material_ui/material_ui.dart';

import '../../core/widgets/app_state_builder.dart';
import 'devices_tab.dart';
import 'household_tab.dart';
import 'residents_tab.dart';
import 'rooms_tab.dart';

class ConfigPage extends StatelessWidget {
  const ConfigPage({super.key});

  @override
  Widget build(BuildContext context) {
    return AppStateBuilder(
      builder: (context, state) => DefaultTabController(
        length: 4,
        child: Column(
          children: [
            const TabBar(
              tabs: [
                Tab(icon: Icon(Icons.meeting_room_outlined), text: '房間'),
                Tab(icon: Icon(Icons.devices_other), text: '裝置'),
                Tab(icon: Icon(Icons.people_outline), text: '住戶'),
                Tab(icon: Icon(Icons.home_outlined), text: '家庭'),
              ],
            ),
            Expanded(
              child: TabBarView(
                children: [
                  RoomsTab(state: state),
                  DevicesTab(state: state),
                  ResidentsTab(state: state),
                  HouseholdTab(household: state.household),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
