@module1
Feature: US 1.11 Filter the inventory of backups
  As an Administrador, I want to filter the inventory of backups so that I can find the copy I need.

  Background:
    Given a backup was generated
    And the Administrador is signed in
    And they open the menu "Respaldos"

  Scenario: 1.11.1 Filter by date range
    When they filter by "Desde" with "{today.iso}"
    And they filter by "Hasta" with "{today.iso}"
    And they search
    Then the list shows "{backup.file_name}"

  Scenario: 1.11.2 Filter by size
    When they filter by "Tamaño mín. (KB)" with "100000"
    And they search
    Then the screen says "Ningún respaldo cumple los filtros aplicados."

  Scenario: 1.11.3 Filter by type (retention)
    When they filter by "Retención" with "Mensual"
    And they search
    Then every row of the list shows "Mensual"

  Scenario: 1.11.4 Filter by integrity
    When they filter by "Integridad" with "Corrupto"
    And they search
    Then the list does not show "{backup.file_name}"

  Scenario: 1.11.5 Combined filters keep only what meets all of them
    When they filter by "Desde" with "{today.iso}"
    And they filter by "Integridad" with "Corrupto"
    And they search
    Then the list does not show "{backup.file_name}"

  Scenario: 1.11.6 No match says so
    When they filter by "Tamaño mín. (KB)" with "100000"
    And they search
    Then the screen says "Ningún respaldo cumple los filtros aplicados."
