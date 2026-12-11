/// 前端進入點：啟動 Flutter Web App。
///
/// 執行方式（在 frontend/ 資料夾內）：
///   flutter run -d chrome
library;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'app.dart';

void main() {
  // ProviderScope 是 Riverpod 的「容器」，所有 provider 的資料都存在這裡（第 3 步開始使用）
  runApp(const ProviderScope(child: SmartHomeApp()));
}
