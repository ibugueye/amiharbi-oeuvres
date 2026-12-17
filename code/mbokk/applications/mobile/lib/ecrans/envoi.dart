// L'envoi en deux temps (chapitre 10) : un devis qui montre le bénéficiaire et les frais,
// puis la confirmation avec le code secret.
import 'package:flutter/material.dart';

import '../api.dart';

class EcranEnvoi extends StatefulWidget {
  const EcranEnvoi({super.key, required this.api});
  final ApiMbokk api;
  @override
  State<EcranEnvoi> createState() => _EtatEnvoi();
}

class _EtatEnvoi extends State<EcranEnvoi> {
  final _numero = TextEditingController();
  final _montant = TextEditingController();
  String? _erreur;

  Future<void> _preparer() async {
    setState(() => _erreur = null);
    try {
      final devis = await widget.api.appeler('POST', '/v1/envois/devis',
          corps: {'telephone': _numero.text, 'montant': int.parse(_montant.text)});
      if (!mounted) return;
      final code = await _demanderCode(devis);
      if (code == null) return;
      await widget.api.appeler('POST', '/v1/envois',
          corps: {'jeton': devis['jeton']}, codeSecret: code);
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Envoi effectué')));
      Navigator.of(context).pop();
    } on RefusMbokk catch (e) {
      setState(() => _erreur = e.message);
    } on FormatException {
      setState(() => _erreur = 'Montant invalide');
    }
  }

  Future<String?> _demanderCode(Map<String, dynamic> devis) {
    final code = TextEditingController();
    return showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text('Envoyer ${devis['montant']} F à ${devis['beneficiaire']} ?'),
        content: Column(mainAxisSize: MainAxisSize.min, children: [
          Text('Frais : ${devis['frais']} F — Total : ${devis['total']} F'),
          TextField(
              controller: code,
              obscureText: true,
              keyboardType: TextInputType.number,
              maxLength: 6,
              decoration: const InputDecoration(labelText: 'Code secret')),
        ]),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context), child: const Text('Annuler')),
          FilledButton(
              onPressed: () => Navigator.pop(context, code.text), child: const Text('Confirmer')),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Envoyer de l\'argent')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          TextField(
              controller: _numero,
              keyboardType: TextInputType.phone,
              decoration: const InputDecoration(labelText: 'Numéro du bénéficiaire')),
          TextField(
              controller: _montant,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: 'Montant (F CFA)')),
          if (_erreur != null) Text(_erreur!, style: const TextStyle(color: Colors.red)),
          const SizedBox(height: 16),
          FilledButton(onPressed: _preparer, child: const Text('Continuer')),
        ]),
      ),
    );
  }
}
