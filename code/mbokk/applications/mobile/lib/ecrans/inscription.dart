import 'package:flutter/material.dart';

import '../api.dart';
import 'accueil.dart';

class EcranInscription extends StatefulWidget {
  const EcranInscription({super.key, required this.api});
  final ApiMbokk api;
  @override
  State<EcranInscription> createState() => _EtatInscription();
}

class _EtatInscription extends State<EcranInscription> {
  final _telephone = TextEditingController();
  final _code = TextEditingController();
  bool _codeDemande = false;
  String? _erreur;

  Future<void> _suivant() async {
    setState(() => _erreur = null);
    try {
      if (!_codeDemande) {
        await widget.api.demanderCode(_telephone.text);
        setState(() => _codeDemande = true);
      } else {
        await widget.api.enregistrer(_telephone.text, _code.text, 'Mon téléphone');
        if (!mounted) return;
        Navigator.of(context).pushReplacement(
            MaterialPageRoute(builder: (_) => EcranAccueil(api: widget.api)));
      }
    } on RefusMbokk catch (e) {
      setState(() => _erreur = e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Bienvenue sur Mbokk')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          TextField(
              controller: _telephone,
              keyboardType: TextInputType.phone,
              decoration: const InputDecoration(labelText: 'Numéro de téléphone')),
          if (_codeDemande)
            TextField(
                controller: _code,
                keyboardType: TextInputType.number,
                maxLength: 6,
                decoration: const InputDecoration(labelText: 'Code reçu par SMS')),
          if (_erreur != null) Text(_erreur!, style: const TextStyle(color: Colors.red)),
          const SizedBox(height: 16),
          FilledButton(onPressed: _suivant, child: Text(_codeDemande ? 'Valider' : 'Recevoir un code')),
        ]),
      ),
    );
  }
}
