/// 裝置列表：依房間分組（提案 3 Live monitoring）。
library;

import 'package:material_ui/material_ui.dart';

import '../../../core/models/models.dart';
import 'device_tile.dart';

class DeviceList extends StatelessWidget {
  const DeviceList({super.key, required this.state});

  final AppState state;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        for (final room in state.rooms)
          if (state.devicesInRoom(room.id) case final devices
              when devices.isNotEmpty)
            Card(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Padding(
                    padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
                    child: Text(
                      room.name,
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                  ),
                  for (final device in devices) DeviceTile(device: device),
                ],
              ),
            ),
      ],
    );
  }
}
