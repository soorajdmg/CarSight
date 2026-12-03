import 'package:flutter/material.dart';

void main() {
  runApp(const CarSightApp());
}

class CarSightApp extends StatelessWidget {
  const CarSightApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'CarSight',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.indigo),
        useMaterial3: true,
      ),
      home: const Scaffold(
        body: Center(child: Text('CarSight — connecting…')),
      ),
    );
  }
}
