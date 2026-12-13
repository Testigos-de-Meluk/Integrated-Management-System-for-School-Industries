@module1
Feature: US 1.23 Unlock a locked account
  As an Administrador, I want to unlock a locked account so that an employee can work again
  without waiting.

  Background:
    Given an active Operador account
    And the account was locked after 3 failed attempts

  Scenario: 1.23.1 The list of accounts shows which ones are locked
    Given the Administrador is signed in
    When they look for the account in "Cuentas y permisos"
    Then the account is marked "Bloqueada"

  Scenario: 1.23.2 Unlocking removes the lock and the failed attempts
    Given the Administrador is signed in
    When they look for the account in "Cuentas y permisos"
    And they unlock it
    Then the account is no longer marked "Bloqueada"
    And the person can enter with their email address and password

  Scenario: 1.23.3 The unlock is recorded in the activity log
    Given the Administrador is signed in
    When they look for the account in "Cuentas y permisos"
    And they unlock it
    Then the activity log records the unlock of the account

  Scenario: 1.23.4 An Operador cannot unlock accounts
    Given the Operador is signed in
    Then the system refuses that they unlock the account, with "No tiene permisos para realizar esta acción"
