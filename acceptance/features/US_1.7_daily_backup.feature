@module1 @manual
Feature: US 1.7 Automatic encrypted backup at the end of each workday
  As an Administrador, I want the system to back up the database automatically at the end of each
  workday so that the company's information is protected against loss or failures.

  These criteria depend on the clock (18:00 every day); they are checked by people in the alpha
  session. The same backup routine runs in "Respaldar ahora" (US 1.24, automated) and is covered by
  the backend tests of the backups module.

  Scenario: 1.7.1 At 18:00 a backup starts, full the first of the month, differential the others
    Given the system is running at 18:00
    Then a backup is generated, full if it is the first of the month and differential otherwise
    And if the computer was off at 18:00 the backup runs as soon as it starts again

  Scenario: 1.7.2 The backup contains only the PostgreSQL database
    Given the automatic backup finished
    Then its file contains only the database

  Scenario: 1.7.3 The backup is stored encrypted in a local folder
    Given the automatic backup finished
    Then its file is encrypted in the backups folder of the machine

  Scenario: 1.7.4 The backup gets its SHA-256 signature
    Given the automatic backup finished
    Then the inventory shows its integrity checked against its SHA-256 signature
