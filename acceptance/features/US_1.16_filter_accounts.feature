@module1
Feature: US 1.16 Filter and search user accounts
  As an Administrador, I want to filter and search user accounts so that I can quickly find the
  account I need to manage.

  Background:
    Given an active Operador account
    And the Administrador is signed in
    And they open the menu "Cuentas y permisos"

  Scenario: 1.16.1 Search by name
    When they filter by "Nombre" with "{account.name}"
    And they search
    Then the list shows "{account.email}"
    And the list does not show "{me.email}"

  Scenario: 1.16.2 Search by email
    When they filter by "Correo" with "{account.email}"
    And they search
    Then the list shows "{account.name}"

  Scenario: 1.16.3 Filter by role
    When they filter by "Rol" with "Operador"
    And they search
    Then every row of the list shows "Operador"

  Scenario: 1.16.4 Combined filters keep only what meets all of them
    When they filter by "Correo" with "{account.email}"
    And they filter by "Rol" with "Administrador"
    And they search
    Then the screen says "No se encontraron cuentas con los filtros aplicados."

  Scenario: 1.16.5 No match says so
    When they filter by "Nombre" with "Nadie Con Este Nombre"
    And they search
    Then the screen says "No se encontraron cuentas con los filtros aplicados."
