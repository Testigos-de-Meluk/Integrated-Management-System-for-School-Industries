@module2
Feature: US 2.20 History of quotations and work orders of a customer
  As an Operador, I want to consult the chronological history of quotations and work orders of a
  customer so that I can evaluate the commercial relationship.

  Scenario: 2.20.1 The history lists the quotations and work orders of the customer
    Given a customer registered with a NIT
    And a work order of the customer
    And the Administrador is signed in
    When they open the profile of the customer
    Then the tab "Cotizaciones" lists the quotation of the work order
    And the tab "Órdenes de trabajo" lists the work order

  Scenario: 2.20.2 The history is shown in pages
    Given a customer registered with a NIT
    And a work order of the customer
    And the Administrador is signed in
    When they open the profile of the customer
    Then the history says how many records there are

  Scenario: 2.20.3 Without records the history says so
    Given a customer registered with a NIT
    And the Operador is signed in
    When they open the profile of the customer
    Then the screen says "Este cliente aún no tiene cotizaciones."
