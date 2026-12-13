@module1
Feature: US 1.21 Reactivate deactivated user accounts
  As an Administrador, I want to reactivate previously deactivated user accounts so that I can give
  back access to the people who need it again.

  Background:
    Given an active Operador account
    And the account has already linked its authenticator app
    And the account was deactivated by an Administrador
    And the Administrador is signed in
    And they look for the account in "Cuentas y permisos"

  Scenario: 1.21.1 An inactive account can be reactivated
    Then the row of the account offers "Reactivar"

  Scenario: 1.21.2 Reactivating gives back the status "Activo"
    When they reactivate the account
    Then the account is marked "Activo"

  Scenario: 1.21.3 The person signs in again with the two-step verification
    When they reactivate the account
    Then the person is asked for the 6-digit code when signing in
