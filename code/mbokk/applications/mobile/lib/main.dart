import 'package:flutter/material.dart';

import 'api.dart';
import 'ecrans/accueil.dart';
import 'ecrans/inscription.dart';

const adresse = String.fromEnvironment('MBOKK_API', defaultValue: 'http://10.0.2.2:8000');

void main() => runApp(MbokkApp(api: ApiMbokk(adresse)));

class MbokkApp extends StatelessWidget {
  const MbokkApp({super.key, required this.api});
  final ApiMbokk api;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Mbokk',
      theme: ThemeData(colorSchemeSeed: const Color(0xFF0B6E4F), useMaterial3: true),
      home: FutureBuilder<bool>(
        future: api.estEnregistre(),
        builder: (context, etat) {
          if (!etat.hasData) return const Scaffold(body: Center(child: CircularProgressIndicator()));
          return etat.data! ? EcranAccueil(api: api) : EcranInscription(api: api);
        },
      ),
    );
  }
}
