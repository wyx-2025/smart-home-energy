/// 用電與室溫曲線圖（最近 4 小時），資料來自前端自己記的歷史（提案 3 Live monitoring）。
library;

import 'package:fl_chart/fl_chart.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/format.dart';
import '../../../core/history.dart';
import '../../../core/models/models.dart';

/// 房間線條的顏色，依房間順序輪流使用
const roomColors = [
  Colors.blue,
  Colors.purple,
  Colors.teal,
  Colors.brown,
  Colors.pink,
  Colors.indigo,
];

class HistoryCharts extends StatelessWidget {
  const HistoryCharts({super.key, required this.history, required this.rooms});

  final List<HistoryPoint> history;

  /// 用來決定房間的名稱與顏色
  final List<Room> rooms;

  @override
  Widget build(BuildContext context) {
    if (history.length < 2) {
      return const Card(
        child: ListTile(
          leading: Icon(Icons.show_chart),
          title: Text('圖表資料累積中'),
          subtitle: Text('時鐘前進後就會開始畫線（最多顯示最近 4 小時）'),
        ),
      );
    }
    return Wrap(
      spacing: 12,
      runSpacing: 12,
      children: [
        _ChartCard(
          title: '用電（kW）',
          minY: 0, // 用電從 0 開始畫，比較看得出多寡
          legend: const [
            _Legend('總功率', Colors.orange),
            _Legend('容量', Colors.red, dashed: true),
          ],
          lines: [
            _line([
              for (final p in history) FlSpot(p.minute.toDouble(), p.totalKw),
            ], Colors.orange),
            _line(
              [
                for (final p in history)
                  FlSpot(p.minute.toDouble(), p.capacityKw),
              ],
              Colors.red,
              dashed: true,
            ),
          ],
        ),
        _ChartCard(
          title: '室溫（°C）',
          legend: [
            for (final (i, r) in rooms.indexed)
              _Legend(r.name, roomColors[i % roomColors.length]),
            const _Legend('室外', Colors.grey, dashed: true),
          ],
          lines: [
            for (final (i, r) in rooms.indexed)
              _line([
                for (final p in history)
                  if (p.roomTempsC[r.id] case final t?)
                    FlSpot(p.minute.toDouble(), t),
              ], roomColors[i % roomColors.length]),
            _line(
              [
                for (final p in history)
                  FlSpot(p.minute.toDouble(), p.outdoorTempC),
              ],
              Colors.grey,
              dashed: true,
            ),
          ],
        ),
      ],
    );
  }

  /// 一條折線：不畫圓點，虛線用來表示「上限 / 參考值」。
  static LineChartBarData _line(
    List<FlSpot> spots,
    Color color, {
    bool dashed = false,
  }) => LineChartBarData(
    spots: spots,
    color: color,
    barWidth: 2,
    dotData: const FlDotData(show: false),
    dashArray: dashed ? [6, 4] : null,
  );
}

/// 圖例的一項
class _Legend {
  const _Legend(this.label, this.color, {this.dashed = false});

  final String label;
  final Color color;
  final bool dashed;
}

/// 一張圖表卡片：標題、圖例、折線圖。
class _ChartCard extends StatelessWidget {
  const _ChartCard({
    required this.title,
    required this.legend,
    required this.lines,
    this.minY,
  });

  final String title;
  final List<_Legend> legend;
  final List<LineChartBarData> lines;

  /// Y 軸最小值；null = 依資料自動決定
  final double? minY;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 520,
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(title, style: Theme.of(context).textTheme.titleMedium),
              const SizedBox(height: 4),
              Wrap(
                spacing: 12,
                children: [
                  for (final l in legend)
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Container(
                          width: 16,
                          height: l.dashed ? 2 : 3,
                          color: l.color,
                        ),
                        const SizedBox(width: 4),
                        Text(l.label, style: const TextStyle(fontSize: 12)),
                      ],
                    ),
                ],
              ),
              const SizedBox(height: 12),
              SizedBox(
                height: 220,
                child: LineChart(
                  LineChartData(
                    lineBarsData: lines,
                    minY: minY,
                    lineTouchData: const LineTouchData(enabled: false),
                    titlesData: FlTitlesData(
                      topTitles: const AxisTitles(),
                      rightTitles: const AxisTitles(),
                      leftTitles: const AxisTitles(
                        sideTitles: SideTitles(
                          showTitles: true,
                          reservedSize: 44,
                        ),
                      ),
                      bottomTitles: AxisTitles(
                        sideTitles: SideTitles(
                          showTitles: true,
                          reservedSize: 28,
                          interval: _xInterval(lines),
                          getTitlesWidget: (value, meta) => SideTitleWidget(
                            meta: meta,
                            // 只顯示 HH:MM
                            child: Text(
                              formatClock(value.round()).split(' ').last,
                              style: const TextStyle(fontSize: 11),
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                  duration: Duration.zero, // 資料每秒更新，不要動畫
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  /// X 軸刻度間隔：資料跨度在 1 小時內每 15 分鐘一格，否則每小時一格。
  static double _xInterval(List<LineChartBarData> lines) {
    final xs = lines.expand((l) => l.spots).map((s) => s.x);
    if (xs.isEmpty) return 60;
    final span =
        xs.reduce((a, b) => a > b ? a : b) - xs.reduce((a, b) => a < b ? a : b);
    return span <= 60 ? 15 : 60;
  }
}
