@module2
Feature: US 2.14 Consult the paginated list of customers
  As an Operador, I want to consult a paginated list of customers so that I know the registered
  customers and can reach their information.

  Background:
    Given a customer registered with a NIT
    And the Operador is signed in
    And they open the menu "Clientes"

  Scenario: 2.14.1 The customers are listed in pages
    Then the list says how many results there are and is paginated

  Scenario: 2.14.2 Each customer shows name, NIT or document, commercial contact and status
    Then the list has the columns "NIT / documento", "Nombre o razón social", "Contacto comercial" and "Estado"

  Scenario: 2.14.3 Each row leads to the customer's profile
    When they filter by "NIT o documento" with "{customer.tax_id}"
    And they search
    And they choose "Ver ficha"
    Then the profile of the customer is shown

  Scenario: 2.14.4 The screen offers to register, modify and deactivate customers
    When they filter by "NIT o documento" with "{customer.tax_id}"
    And they search
    And they choose "Ver ficha"
    Then the screen offers "Editar datos" and "Desactivar cliente"
    And from the list the screen offers "Registrar cliente"

  @manual
  Scenario: 2.14.5 Without customers the list says so
    Given no customer is registered
    Then the screen says "No hay clientes registrados."
