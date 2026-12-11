@module2
Feature: US 2.15 Filter and search customers
  As an Operador, I want to filter and search customers so that I quickly find the ones I need.

  Background:
    Given a customer registered with a NIT
    And the Operador is signed in
    And they open the menu "Clientes"

  Scenario: 2.15.1 Filter by NIT or document
    When they filter by "NIT o documento" with "{customer.tax_id}"
    And they search
    Then the list shows "{customer.name}"

  Scenario: 2.15.2 Filter by name
    When they filter by "Nombre o razón social" with "{customer.name}"
    And they search
    Then the list shows "{customer.tax_id}"

  Scenario: 2.15.3 Filter by status
    When they filter by "Nombre o razón social" with "{customer.name}"
    And they filter by "Estado" with "Inactivo"
    And they search
    Then the list does not show "{customer.tax_id}"

  Scenario: 2.15.4 Combined filters keep only what meets all of them
    When they filter by "Nombre o razón social" with "{customer.name}"
    And they filter by "Estado" with "Activo"
    And they search
    Then the list shows "{customer.tax_id}"
    And every row of the list shows "Activo"

  Scenario: 2.15.5 An unknown NIT says that the customer does not exist
    When they filter by "NIT o documento" with "123456789"
    And they search
    Then the screen says "No existe un cliente con ese NIT o número de documento."
