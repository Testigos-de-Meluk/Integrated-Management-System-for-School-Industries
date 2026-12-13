@module1
Feature: US 1.24 Run a backup at once
  As an Administrador, I want to run a backup at once so that I can protect the data before a
  risky change or should the scheduled one fail.

  Scenario: 1.24.1 "Respaldar ahora" starts a backup immediately
    Given the Administrador is signed in
    When they open the menu "Respaldos"
    And they run a backup now
    Then the screen says "Respaldo generado"

  Scenario: 1.24.2 It follows the rules of the scheduled backup
    Given the Administrador is signed in
    When they open the menu "Respaldos"
    And they run a backup now
    Then the new backup is an encrypted file, full or differential, with a verified signature

  Scenario: 1.24.3 The finished backup appears in the inventory
    Given the Administrador is signed in
    When they open the menu "Respaldos"
    And they run a backup now
    Then the new backup is listed in the inventory

  Scenario: 1.24.4 The backup is recorded in the activity log
    Given the Administrador is signed in
    When they open the menu "Respaldos"
    And they run a backup now
    Then the activity log records the new backup

  Scenario: 1.24.5 An Operador cannot run a backup
    Given the Operador is signed in
    Then the system refuses that they run a backup, with "No tiene permisos para realizar esta acción"
