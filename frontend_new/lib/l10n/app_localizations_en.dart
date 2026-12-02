// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appTitle => 'SmartSpend';

  @override
  String get appTagline => 'Manage your finances with ease';

  @override
  String get welcomeBack => 'Welcome Back!';

  @override
  String get signInToContinue => 'Sign in to continue';

  @override
  String get email => 'Email';

  @override
  String get password => 'Password';

  @override
  String get login => 'Login';

  @override
  String get register => 'Register';

  @override
  String get dontHaveAccount => 'Don\'t have an account?';

  @override
  String get continueWithGoogle => 'Continue with Google';

  @override
  String unlockWithBiometric(String biometricType) {
    return 'Unlock with $biometricType';
  }

  @override
  String get yourBalance => 'Your Balance';

  @override
  String get financialSummary => 'Financial Summary';

  @override
  String get income => 'Income';

  @override
  String get expense => 'Expense';

  @override
  String get net => 'Net';

  @override
  String get topSpendingCategories => 'Top Spending Categories';

  @override
  String get spendingBreakdown => 'Spending Breakdown';

  @override
  String get incomeVsExpense => 'Income vs Expense';

  @override
  String get recentTransactions => 'Recent Transactions';

  @override
  String get quickAccess => 'Quick Access';

  @override
  String get transactions => 'Transactions';

  @override
  String get recurring => 'Recurring';

  @override
  String get categories => 'Categories';

  @override
  String get reports => 'Reports';

  @override
  String get settings => 'Settings';

  @override
  String get aiAssistant => 'AI Assistant';

  @override
  String get language => 'Language';

  @override
  String get languageSystem => 'System default';

  @override
  String get languageEnglish => 'English';

  @override
  String get languageFrench => 'French';

  @override
  String get offlineMode => 'Offline mode';

  @override
  String get retry => 'Retry';

  @override
  String get cancel => 'Cancel';

  @override
  String get save => 'Save';

  @override
  String get delete => 'Delete';

  @override
  String get refresh => 'Refresh';
}
