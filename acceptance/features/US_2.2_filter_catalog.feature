@module2
Feature: US 2.2 Filter the catalog
  As an Operador, I want to filter the products of the catalog so that I find the one I need fast.

  Background:
    Given a product of the catalog
    And the Operador is signed in
    And they open the menu "Catálogo"

  Scenario: 2.2.1 Filter by code
    When they filter by "Código" with "{product.code}"
    And they search
    Then the list shows "{product.name}"

  Scenario: 2.2.2 Filter by description
    When they filter by "Descripción" with "{product.name}"
    And they search
    Then the list shows "{product.code}"

  Scenario: 2.2.3 Filter by status
    When they filter by "Estado" with "Inactivo"
    And they search
    Then the list does not show "{product.code}"

  Scenario: 2.2.4 Combined filters keep only what meets all of them
    When they filter by "Código" with "{product.code}"
    And they filter by "Unidad de medida" with "Unidad"
    And they filter by "Estado" with "Activo"
    And they search
    Then the list shows "{product.name}"

  Scenario: 2.2.5 No match says so
    When they filter by "Código" with "NO-EXISTE-999"
    And they search
    Then the screen says "No se encontraron productos con los filtros aplicados."
