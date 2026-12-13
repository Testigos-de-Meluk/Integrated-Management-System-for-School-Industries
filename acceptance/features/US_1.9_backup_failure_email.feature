@module1 @manual
Feature: US 1.9 Email when the automatic backup fails
  As an Administrador, I want to receive an email when the automatic backup fails so that I can act
  in time and not be left without a copy.

  Making the real backup fail needs to break the database tools on purpose; this is checked in the
  alpha session and by the backend tests of the scheduled backup.

  Scenario: 1.9.1 Every active administrator is emailed
    Given the scheduled backup fails
    Then every active Administrador and Superadministrador receives an email

  Scenario: 1.9.2 The email says which backup failed
    Given the scheduled backup fails
    Then the email says "Fallo en la ejecución del respaldo automático del" and the date

  Scenario: 1.9.3 The failed backup is not offered in the inventory
    Given the scheduled backup fails
    Then the inventory does not offer it for download or restoration
