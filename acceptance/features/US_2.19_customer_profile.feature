@module2
Feature: US 2.19 Unified profile of a customer
  As an Operador, I want to consult the unified profile of a customer, identified by NIT or
  document, so that I know its information before a negotiation.

  Background:
    Given a customer registered with a NIT
    And the Operador is signed in

  Scenario: 2.19.1 The profile is identified by the NIT
    When they open the profile of the customer
    Then the address of the page is the NIT of the customer

  Scenario: 2.19.2 The profile shows name, NIT, address, phone and email
    When they open the profile of the customer
    Then the profile shows "{customer.name}", "{customer.tax_id}", "Calle 1 # 2-3", "6010000000" and "compras@example.com"

  Scenario: 2.19.3 The profile joins general data, history and notes
    When they open the profile of the customer
    Then the profile shows "Datos generales y de contacto", "Historial de cotizaciones y órdenes de trabajo" and "Notas privadas"

  Scenario: 2.19.4 An unknown NIT says that the customer does not exist
    When they open "/clientes/900000001-0"
    Then the screen says "El cliente no existe."
