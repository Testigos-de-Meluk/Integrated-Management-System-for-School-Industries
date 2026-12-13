@module1
Feature: US 1.4 Access depends only on the role of the account
  As an Administrador, I want access to modules, views and actions to depend exclusively on each
  account's role so that each person only uses what their position needs.

  Scenario: 1.4.1 The menu shows only the modules of the role
    Given the Operador is signed in
    Then the menu shows "Catálogo", "Clientes", "Órdenes de trabajo" and "Exportación a Odoo"
    And the menu does not show "Cotizaciones", "Respaldos", "Bitácora" or "Cuentas y permisos"

  Scenario: 1.4.2 Typing the address of a forbidden screen is refused
    Given the Operador is signed in
    When they open "/respaldos"
    Then the system denies it with the message "No tiene permisos para realizar esta acción"

  Scenario: 1.4.3 A forbidden operation is refused even if it is not in the interface
    Given the Operador is signed in
    Then the system refuses that they open the quotations tray, with "No tiene permisos para realizar esta acción"

  Scenario: 1.4.4 Only the three fixed profiles exist
    Given the Administrador is signed in
    When they open the form to create an account
    Then the role options are exactly "Superadministrador", "Administrador" and "Operador"

  Scenario: 1.4.5 A new role applies at once
    Given the Operador is signed in
    When an Administrador changes their role to Administrador
    And they reload the page
    Then the menu shows "Cotizaciones"
