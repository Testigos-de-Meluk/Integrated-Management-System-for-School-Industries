@module2
Feature: US 2.11 Suggested dispatch date
  As an Administrador, I want the system to suggest a dispatch date on quotations so that customers
  know the projected delivery times.

  Scenario: 2.11.1 With history, the quotation gets an estimated dispatch date
    Given a product with 3 real dispatches
    When a potential customer requests a quotation for that product
    Then the summary shows an estimated dispatch date

  Scenario: 2.11.2 The suggestion comes from the real dispatches of the product
    Given a product with 3 real dispatches
    And a quotation requested with that product
    And the Administrador is signed in
    When they open the quotation
    Then the screen says "Sugerida según tiempos históricos."

  Scenario: 2.11.3 Changing products or quantities recalculates the suggestion
    Given a product with 3 real dispatches
    And a quotation requested with that product
    And the Administrador is signed in
    When they open the quotation
    And they change the quantity to 500 and save the changes with a reason
    Then there is no suggested date for the new quantity

  Scenario: 2.11.4 Without enough history there is no suggestion
    Given a quotation requested in the portal
    And the Administrador is signed in
    When they open the quotation
    Then the screen says "Sin datos históricos suficientes para estimar la fecha de despacho"

  Scenario: 2.11.5 The date stays visible when the quotation is managed
    Given a product with 3 real dispatches
    And a quotation requested with that product
    And the Administrador is signed in
    When they open the quotation
    Then the dispatch date field shows the suggested date
