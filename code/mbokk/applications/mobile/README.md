# Application mobile de démonstration

Écrite en Flutter, elle suit le protocole du client de référence Python
(`src/mbokk/canaux/client.py`), qui est, lui, testé contre l'API.

**Avertissement.** Ce code n'a pas été compilé dans l'environnement où le livre a été
écrit (pas de SDK Flutter disponible). Lancez `flutter pub get` puis `flutter analyze`
avant toute chose, et signalez les erreurs dans le dépôt.

```bash
flutter create . --platforms=android   # génère les dossiers de plate-forme manquants
flutter pub get
flutter run --dart-define=MBOKK_API=http://10.0.2.2:8000
```
