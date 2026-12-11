/// 時鐘控制：暫停 / 繼續、手動前進、速度（提案 6.1、6.11）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/form_utils.dart';
import '../../../core/models/models.dart';
import '../../../core/providers.dart';
import '../../../core/widgets/feedback.dart';
import 'sim_card.dart';

/// 「前進」按鈕提供的分鐘數
const stepChoices = [1, 10, 60];

/// 速度滑桿範圍（後端限制 0 < speed ≤ 120）
const minSpeed = 1.0;
const maxSpeed = 120.0;

class ClockCard extends ConsumerStatefulWidget {
  const ClockCard({super.key, required this.clock});

  final Clock clock;

  @override
  ConsumerState<ClockCard> createState() => _ClockCardState();
}

class _ClockCardState extends ConsumerState<ClockCard> {
  /// 拖動滑桿時的暫時值；放開後才送給後端，之後清回 null 改用後端的值
  double? _dragSpeed;

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);
    final clock = widget.clock;
    final speed = (_dragSpeed ?? clock.speed).clamp(minSpeed, maxSpeed);
    return SimCard(
      title: '時鐘',
      icon: Icons.schedule,
      subtitle: '暫停時可以用「前進」一步一步觀察控制器的決策',
      children: [
        // 用 Wrap，手機上放不下時狀態會換到下一行
        Wrap(
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Text(clock.text, style: Theme.of(context).textTheme.headlineSmall),
            const SizedBox(width: 12),
            Icon(clock.paused ? Icons.pause_circle : Icons.play_circle),
            const SizedBox(width: 4),
            Text(clock.paused ? '已暫停' : '執行中'),
          ],
        ),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            clock.paused
                ? FilledButton.icon(
                    icon: const Icon(Icons.play_arrow),
                    label: const Text('繼續'),
                    onPressed: () => runApi(context, api.resume),
                  )
                : FilledButton.icon(
                    icon: const Icon(Icons.pause),
                    label: const Text('暫停'),
                    onPressed: () => runApi(context, api.pause),
                  ),
            for (final m in stepChoices)
              OutlinedButton(
                onPressed: () => runApi(context, () => api.step(m)),
                child: Text('前進 $m 分'),
              ),
          ],
        ),
        const SizedBox(height: 12),
        Text('速度：每秒 ${formatNumber(speed.roundToDouble())} 個模擬分鐘'),
        Slider(
          value: speed,
          min: minSpeed,
          max: maxSpeed,
          divisions: (maxSpeed - minSpeed).round(),
          label: '${speed.round()}',
          onChanged: (v) => setState(() => _dragSpeed = v),
          onChangeEnd: (v) async {
            await runApi(context, () => api.setSpeed(v.roundToDouble()));
            if (mounted) setState(() => _dragSpeed = null);
          },
        ),
      ],
    );
  }
}
