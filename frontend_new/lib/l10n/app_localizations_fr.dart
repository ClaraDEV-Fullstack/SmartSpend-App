// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for French (`fr`).
class AppLocalizationsFr extends AppLocalizations {
  AppLocalizationsFr([String locale = 'fr']) : super(locale);

  @override
  String get appTitle => 'SmartSpend';

  @override
  String get appTagline => 'Gérez vos finances en toute simplicité';

  @override
  String get welcomeBack => 'Bon retour !';

  @override
  String get signInToContinue => 'Connectez-vous pour continuer';

  @override
  String get email => 'E-mail';

  @override
  String get password => 'Mot de passe';

  @override
  String get login => 'Connexion';

  @override
  String get register => 'Inscription';

  @override
  String get dontHaveAccount => 'Pas encore de compte ?';

  @override
  String get continueWithGoogle => 'Continuer avec Google';

  @override
  String unlockWithBiometric(String biometricType) {
    return 'Déverrouiller avec $biometricType';
  }

  @override
  String get yourBalance => 'Votre solde';

  @override
  String get financialSummary => 'Résumé financier';

  @override
  String get income => 'Revenus';

  @override
  String get expense => 'Dépenses';

  @override
  String get net => 'Net';

  @override
  String get topSpendingCategories => 'Top catégories de dépenses';

  @override
  String get spendingBreakdown => 'Répartition des dépenses';

  @override
  String get incomeVsExpense => 'Revenus vs dépenses';

  @override
  String get recentTransactions => 'Transactions récentes';

  @override
  String get quickAccess => 'Accès rapide';

  @override
  String get transactions => 'Transactions';

  @override
  String get recurring => 'Récurrentes';

  @override
  String get categories => 'Catégories';

  @override
  String get reports => 'Rapports';

  @override
  String get settings => 'Paramètres';

  @override
  String get aiAssistant => 'Assistant IA';

  @override
  String get language => 'Langue';

  @override
  String get languageSystem => 'Langue du système';

  @override
  String get languageEnglish => 'Anglais';

  @override
  String get languageFrench => 'Français';

  @override
  String get offlineMode => 'Mode hors ligne';

  @override
  String get retry => 'Réessayer';

  @override
  String get cancel => 'Annuler';

  @override
  String get save => 'Enregistrer';

  @override
  String get delete => 'Supprimer';

  @override
  String get refresh => 'Actualiser';
}
