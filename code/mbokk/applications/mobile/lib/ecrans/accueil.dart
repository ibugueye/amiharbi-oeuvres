import 'package:flutter/material.dart';

import '../api.dart';
import 'envoi.dart';

class EcranAccueil extends StatefulWidget {
  const EcranAccueil({super.key, required this.api});
  final ApiMbokk api;
  @override
  State<EcranAccueil> createState() => _EtatAccueil();
}

class _EtatAccueil extends State<EcranAccueil> {
  late Future<Map<String, dynamic>> _moi = widget.api.appeler('GET', '/v1/moi');

  Future<void> _rafraichir() async =>
      setState(() => _moi = widget.api.appeler('GET', '/v1/moi'));

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Mbokk')),
      body: RefreshIndicator(
        onRefresh: _rafraichir,
        child: FutureBuilder<Map<String, dynamic>>(
          future: _moi,
          builder: (context, etat) {
            if (etat.hasError) return ListView(children: [ListTile(title: Text('${etat.error}'))]);
            if (!etat.hasData) return const Center(child: CircularProgressIndicator());
            final moi = etat.data!;
            return ListView(padding: const EdgeInsets.all(24), children: [
              Text('Bonjour ${moi['nom']}', style: Theme.of(context).textTheme.titleMedium),
              const SizedBox(height: 8),
              Text('${moi['solde']} F', style: Theme.of(context).textTheme.displaySmall),
              const SizedBox(height: 24),
              FilledButton.icon(
                icon: const Icon(Icons.send),
                label: const Text('Envoyer'),
                onPressed: () async {
                  await Navigator.of(context).push(
                      MaterialPageRoute(builder: (_) => EcranEnvoi(api: widget.api)));
                  _rafraichir();
                },
              ),
            ]);
          },
        ),
      ),
    );
  }
}
