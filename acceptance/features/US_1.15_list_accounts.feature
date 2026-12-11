@module1
Feature: US 1.15 Consult the list of user accounts
  As an Administrador, I want to consult a paginated list of user accounts so that I know who has
  access to the platform, with what role and in what status.

  Scenario: 1.15.1 The accounts are listed in pages
    Given the Administrador is signed in
    When they open the menu "Cuentas y permisos"
    Then the list says how many results there are and is paginated

  Scenario: 1.15.2 Each account shows name, email, position, role, status and last access
    Given the Administrador is signed in
    When they open the menu "Cuentas y permisos"
    Then the list has the columns "Nombre / correo", "Cargo", "Rol", "Estado" and "Último acceso"

  Scenario: 1.15.3 An account that never signed in says so
    Given an active Operador account
    And the Administrador is signed in
    When they look for the account in "Cuentas y permisos"
    Then the row of "{account.email}" shows "Sin ingresos registrados"

  Scenario: 1.15.4 The list offers to create, edit and deactivate accounts
    Given an active Operador account
    And the Administrador is signed in
    When they look for the account in "Cuentas y permisos"
    Then the screen offers "Crear cuenta"
    And the row of the account offers "Editar" and "Desactivar"

  Scenario: 1.15.5 An Operador cannot open the accounts
    Given the Operador is signed in
    When they open "/cuentas"
    Then the system denies it with the message "No tiene permisos para realizar esta acción"
