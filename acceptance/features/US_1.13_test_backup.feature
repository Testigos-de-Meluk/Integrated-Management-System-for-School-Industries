@module1
Feature: US 1.13 Test a backup in an isolated environment before restoring it
  As an Administrador, I want the system to test a backup in an isolated environment before
  restoring it so that a corrupt copy never puts the operation at risk.

  Background:
    Given a backup was generated
    And the Administrador is signed in
    And they open the menu "Respaldos"

  Scenario: 1.13.1 Restoring starts a guided process with a test in a temporary database
    When they choose to restore the backup
    Then the screen says "Restauración de respaldo"
    And the backup is tested in an isolated environment

  Scenario: 1.13.2 The test does not change the system in use
    Given a product of the catalog
    When they choose to restore the backup
    And the test finishes
    Then the product is still in the catalog

  Scenario: 1.13.3 A successful test says the backup can be restored
    When they choose to restore the backup
    And the test finishes
    Then the screen says "Verificación exitosa. El respaldo es íntegro y apto para restauración"

  @manual
  Scenario: 1.13.4 A corrupt backup stops the process
    Given a corrupted backup
    When they choose to restore it
    Then the screen says "Error en la verificación del respaldo. Restauración cancelada"

  @manual
  Scenario: 1.13.5 A failed or older than 30 minutes test does not allow the final confirmation
    Given a test that failed or finished more than 30 minutes ago
    Then the final restoration option is not enabled

  Scenario: 1.13.6 An Operador cannot start a restoration
    Given the Operador is signed in
    Then the system refuses that they start a restoration, with "No tiene permisos para realizar esta acción"
