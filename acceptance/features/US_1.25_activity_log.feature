@module1
Feature: US 1.25 Consult and export the activity log
  As an Administrador, I want to consult and export the activity log so that I can trace who did
  what and keep evidence.

  Scenario: 1.25.1 The log opens on the last 7 days and cannot be changed
    Given the Administrador is signed in
    When they open the menu "Bitácora"
    Then the filter "Desde" starts 7 days ago
    And the log offers no option to edit or delete entries

  Scenario: 1.25.2 The log can be filtered
    Given a product of the catalog
    And the Administrador is signed in
    When they open the menu "Bitácora"
    And they filter by "Buscar" with "{product.code}"
    And they search
    Then the list shows "{product.code}"
    And the list does not show "Inicio de sesión"

  Scenario: 1.25.3 An entry shows its previous and new values, IP and reason
    Given a product of the catalog
    And the Administrador is signed in
    When they open the menu "Bitácora"
    And they filter by "Buscar" with "{product.code}"
    And they search
    And they open the entry of "{product.code}"
    Then the detail shows "IP de origen", "Campo", "Antes" and "Después"

  Scenario: 1.25.4 A failed login shows the affected account
    Given an active Operador account
    And someone failed to sign in with that account
    And the Administrador is signed in
    When they open the menu "Bitácora"
    And they filter by "Buscar" with "{account.email}"
    And they search
    Then the screen says "Cuenta afectada, no necesariamente quien lo intentó"

  Scenario: 1.25.5 The filtered log is exported to Excel and the export is recorded
    Given the Administrador is signed in
    When they open the menu "Bitácora"
    And they export the log to Excel
    Then an .xlsx file is downloaded
    And the activity log records the export of the log

  Scenario: 1.25.6 An Operador cannot open the log
    Given the Operador is signed in
    When they open "/bitacora"
    Then the system denies it with the message "No tiene permisos para realizar esta acción"
