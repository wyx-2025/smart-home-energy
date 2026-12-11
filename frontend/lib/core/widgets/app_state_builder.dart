/// 讀取後端狀態的共用外殼：等待中、錯誤、有資料三種畫面（儀表板、設定頁、模擬面板共用）。
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../models/models.dart';
import '../providers.dart';

class AppStateBuilder extends ConsumerWidget {
  const AppStateBuilder({super.key, required this.builder});

  /// 有資料時要畫什麼
  final Widget Function(BuildContext context, AppState state) builder;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // AsyncValue 有三種情況：還在等第一筆資料、出錯、有資料
    return switch (ref.watch(appStateProvider)) {
      AsyncData(:final value) => builder(context, value),
      AsyncError(:final error) => CenteredMessage(
        icon: Icons.error_outline,
        text: '無法顯示後端狀態：$error',
      ),
      _ => const CenteredMessage(
        icon: Icons.hourglass_empty,
        text: '等待後端資料…\n請確認後端已啟動（uv run uvicorn app.main:app --reload）',
        loading: true,
      ),
    };
  }
}

/// 置中的提示訊息（等待中或錯誤）。
class CenteredMessage extends StatelessWidget {
  const CenteredMessage({
    super.key,
    required this.icon,
    required this.text,
    this.loading = false,
  });

  final IconData icon;
  final String text;
  final bool loading;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (loading)
            const CircularProgressIndicator()
          else
            Icon(icon, size: 48),
          const SizedBox(height: 16),
          Text(text, textAlign: TextAlign.center),
        ],
      ),
    );
  }
}
