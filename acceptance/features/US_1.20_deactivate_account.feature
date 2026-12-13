@module1
Feature: US 1.20 Deactivate user accounts without deleting them
  As an Administrador, I want to deactivate user accounts without deleting them so that people who
  no longer need access cannot enter, keeping the history.

  Background:
    Given an active Operador account
    And the Administrador is signed in
    And they look for the account in "Cuentas y permisos"

  Scenario: 1.20.1 An active account can be deactivated
    Then the row of the account offers "Desactivar"

  Scenario: 1.20.2 Deactivating changes the status to "Inactivo" and keeps the account
    When they deactivate the account
    Then the account is marked "Inactivo"

  Scenario: 1.20.3 Deactivating closes the session the account has open
    Given the account is signed in on another computer
    When they deactivate the account
    Then the other computer is sent to the login screen

  Scenario: 1.20.4 A deactivated account cannot enter
    When they deactivate the account
    Then the person gets "Su cuenta se encuentra desactivada. Contacte al administrador" when signing in
