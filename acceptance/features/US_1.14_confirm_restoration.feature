@module1
Feature: US 1.14 Confirm the restoration of a verified backup
  As an Administrador, I want to confirm explicitly the restoration of a verified backup over the
  system in use so that I can recover the information in a controlled way.

  Background:
    Given a backup was generated
    And the Administrador is signed in
    And they open the menu "Respaldos"
    And they choose to restore the backup
    And the test finishes

  Scenario: 1.14.1 After a successful test the final confirmation is enabled
    Then the restoration offers the final confirmation

  @manual
  Scenario: 1.14.2 Confirming applies the backup over the system in use
    When they type "RESTAURAR" and restore
    Then the data of the system is the data of the backup

  Scenario: 1.14.3 Cancelling keeps the system in use intact
    When they cancel the restoration
    Then the screen says "Restauración cancelada"

  Scenario: 1.14.4 The confirmation requires typing RESTAURAR
    Then "Restaurar" stays disabled until they type "RESTAURAR"

  Scenario: 1.14.5 A backup of the current state is offered first, selected by default
    Then the option "Hacer un respaldo del estado actual antes de restaurar" is selected

  @manual
  Scenario: 1.14.6 After restoring, every session closes and the administrators are emailed
    When they type "RESTAURAR" and restore
    Then every person must sign in again and the administrators receive an email

  @manual
  Scenario: 1.14.7 A failed restoration leaves the system as it was
    Given the restoration fails
    Then the system in use is as it was and the process says "Restauración fallida"
