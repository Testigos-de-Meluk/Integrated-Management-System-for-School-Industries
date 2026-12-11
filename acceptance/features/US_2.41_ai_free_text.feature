@module2 @manual
Feature: US 2.41 Describe the need in my own words
  As a potential customer, I want to describe what I need in my own words so that the assistant
  proposes the products for me.

  The acceptance system has no AI on purpose (it never calls a real provider): these criteria are
  checked by people in the alpha session with the development AI, and by the backend tests of the
  proposal (with a simulated model) and the frontend tests of the portal.

  Scenario: 2.41.1 The free text field is optional and only shown when the AI is available
    Given the AI is available
    Then the products step shows the optional description field

  Scenario: 2.41.2 The AI proposes active catalog products and quantities
    When the customer describes what they need
    Then the assistant proposes active products of the catalog with quantities

  Scenario: 2.41.3 Nothing is added until the customer confirms it
    When the assistant proposed products
    Then the quotation has no products until the customer confirms them

  Scenario: 2.41.4 Products that are not in the catalog are reported as unavailable
    When the description mentions products that the company does not sell
    Then the assistant reports them as unavailable

  Scenario: 2.41.5 If the AI fails, the products can be chosen by hand
    Given the AI fails
    Then the customer can still choose the products in the form

  Scenario: 2.41.6 The description is not stored
    When the quotation is generated
    Then the text of the description is not stored
