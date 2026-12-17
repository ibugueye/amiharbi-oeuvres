// Le protocole de Mbokk côté téléphone : enregistrement de l'appareil, puis chaque
// requête signée. La clé ne quitte jamais le coffre du système (Keystore, Keychain).
import 'dart:convert';
import 'dart:math';

import 'package:crypto/crypto.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

class RefusMbokk implements Exception {
  RefusMbokk(this.code, this.message);
  final String code;
  final String message;
  @override
  String toString() => message;
}

class ApiMbokk {
  ApiMbokk(this.base);

  final String base;
  final _coffre = const FlutterSecureStorage();
  final _hasard = Random.secure();

  Future<bool> estEnregistre() async => await _coffre.read(key: 'appareil') != null;

  Future<void> demanderCode(String telephone) async {
    await http.post(Uri.parse('$base/v1/acces/code-sms'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'telephone': telephone}));
  }

  Future<void> enregistrer(String telephone, String code, String nom) async {
    final r = await http.post(Uri.parse('$base/v1/acces/appareils'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'telephone': telephone, 'code': code, 'nom': nom}));
    final donnees = _lire(r);
    await _coffre.write(key: 'appareil', value: donnees['appareil'] as String);
    await _coffre.write(key: 'cle', value: donnees['cle'] as String);
  }

  String _nonce() =>
      List.generate(12, (_) => _hasard.nextInt(256).toRadixString(16).padLeft(2, '0')).join();

  /// Même message que le serveur : méthode, chemin, horodatage, nonce, empreinte du corps.
  Future<Map<String, dynamic>> appeler(String methode, String chemin,
      {Map<String, dynamic>? corps, String? codeSecret}) async {
    final appareil = await _coffre.read(key: 'appareil');
    final cle = base64Decode((await _coffre.read(key: 'cle'))!);
    final octets = corps == null ? <int>[] : utf8.encode(jsonEncode(corps));
    final horodatage = DateTime.now().millisecondsSinceEpoch ~/ 1000;
    final nonce = _nonce();
    final message = [methode, chemin, '$horodatage', nonce, sha256.convert(octets).toString()]
        .join('\n');
    final signature = Hmac(sha256, cle).convert(utf8.encode(message)).toString();
    final requete = http.Request(methode, Uri.parse('$base$chemin'))
      ..headers.addAll({
        'Content-Type': 'application/json',
        'X-Appareil': appareil!,
        'X-Horodatage': '$horodatage',
        'X-Nonce': nonce,
        'X-Signature': signature,
        if (codeSecret != null) 'X-Code-Secret': codeSecret,
      })
      ..bodyBytes = octets;
    return _lire(await http.Response.fromStream(await requete.send()));
  }

  Map<String, dynamic> _lire(http.Response r) {
    final donnees = r.body.isEmpty ? <String, dynamic>{} : jsonDecode(r.body);
    if (r.statusCode >= 400) {
      final detail = donnees['detail'];
      if (detail is Map) {
        throw RefusMbokk(detail['code'] as String, detail['message'] as String);
      }
      throw RefusMbokk('erreur', 'Service indisponible, réessayez');
    }
    return Map<String, dynamic>.from(donnees as Map);
  }
}
