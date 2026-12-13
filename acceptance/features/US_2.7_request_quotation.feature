@module2
Feature: US 2.7 Request a quotation in the public portal
  As a potential customer, I want to provide my contact details and the products and quantities I
  need so that I receive a preliminary quotation without creating an account.

  Scenario: 2.7.1 The assistant asks for name, email and phone first
    When a potential customer opens the quotation portal
    Then the portal asks for "Nombre completo *", "Correo electrónico *" and "Teléfono celular *"

  Scenario: 2.7.2 Missing or invalid contact details do not let them advance
    When a potential customer opens the quotation portal
    And they continue with the email "correo-sin-arroba" and no phone
    Then the message "Ingrese un correo electrónico válido." is shown
    And the message "Este campo es obligatorio." is shown
    And they are still on the contact details

  Scenario: 2.7.3 The products come from the active catalog
    Given a product of the catalog
    When a potential customer gives their contact details
    And they look for the product
    Then the product is offered with its code and unit of measure

  Scenario: 2.7.4 A deactivated product is not available
    Given a product of the catalog
    And the product was deactivated
    When a potential customer gives their contact details
    And they look for the product
    Then the screen says "No encontramos productos con esa búsqueda."

  Scenario: 2.7.5 A quantity of zero is not accepted
    Given a product of the catalog
    When a potential customer gives their contact details
    And they look for the product
    And they write the quantity "0"
    Then the message "Ingrese una cantidad entre 1 y 100.000." is shown
    And the product cannot be added

  Scenario: 2.7.6 Each product gets a price range, or "Precio por confirmar" without references
    Given a product with approved prices in recent quotations
    And a product of the catalog
    When a potential customer requests a quotation for both products
    Then the summary shows a price range for the product with approved prices
    And the summary shows "Precio por confirmar" for the product without references
