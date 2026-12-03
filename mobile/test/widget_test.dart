import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:carsight_mobile/main.dart';

void main() {
  testWidgets('App renders connecting text', (WidgetTester tester) async {
    await tester.pumpWidget(const CarSightApp());
    expect(find.textContaining('CarSight'), findsWidgets);
  });
}
