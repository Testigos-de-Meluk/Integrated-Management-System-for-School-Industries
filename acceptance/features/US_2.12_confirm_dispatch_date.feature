@module2
Feature: US 2.12 Confirm the suggested dispatch date
  As an Administrador, I want to confirm the suggested dispatch date so that it becomes the final one.

  Scenario: 2.12.1 Approving with the suggested date keeps it as the final date
    Given a product with 3 real dispatches
    And a quotation requested with that product
    And the Administrador is signed in
    When they open the quotation
    And they approve it with a final price for every product and the suggested date
    Then the final dispatch date is the suggested one

  Scenario: 2.12.2 Without a suggestion there is nothing to confirm
    Given a quotation requested in the portal
    And the Administrador is signed in
    When they open the quotation
    Then there is no option "Usar esta fecha"
    And the dispatch date field is empty

  Scenario: 2.12.3 An approved quotation cannot change its date
    Given a quotation requested in the portal
    And the quotation was approved
    And the Administrador is signed in
    When they open the quotation
    Then the dispatch date cannot be edited
