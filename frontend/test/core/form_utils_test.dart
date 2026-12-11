// 前端第 7 步：表單小工具。

import 'package:flutter_test/flutter_test.dart';
import 'package:smart_home_frontend/core/form_utils.dart';
import 'package:smart_home_frontend/core/widgets/time_field.dart';

void main() {
  test('makeId：由名稱產生不重複的 id', () {
    expect(makeId('Guest Room', []), 'guest_room');
    expect(makeId('  Den AC! ', []), 'den_ac');
    expect(makeId('Study', ['study']), 'study_2');
    expect(makeId('Study', ['study', 'study_2']), 'study_3');
    expect(makeId('客房', []), 'item');
  });

  test('parseNumberList：逗號、全形逗號、空白都可以分隔', () {
    expect(parseNumberList('0.8, 1.4, 2'), [0.8, 1.4, 2.0]);
    expect(parseNumberList('1，2 3'), [1.0, 2.0, 3.0]);
    expect(parseNumberList(''), isNull);
    expect(parseNumberList('1, abc'), isNull);
  });

  test('formatNumberList', () {
    expect(formatNumberList([0.8, 1.4, 2.0]), '0.8, 1.4, 2');
  });

  test('numberInRange', () {
    expect(numberInRange('25', min: 16, max: 30), isNull);
    expect(numberInRange('35', min: 16, max: 30), '不能大於 30');
    expect(numberInRange('x'), '請輸入數字');
    expect(requiredText('  '), '必填');
  });

  test('時間：接受 8:10，整理成 08:10；超出範圍或格式錯誤回傳 null', () {
    expect(normalizeHhmm('8:10'), '08:10');
    expect(normalizeHhmm(' 18:30 '), '18:30');
    expect(normalizeHhmm('24:00'), isNull);
    expect(normalizeHhmm('7:5'), isNull);
    expect(validateHhmm('', required: false), isNull);
    expect(validateHhmm('25:00'), '格式是 HH:MM，例如 18:30');
  });
}
