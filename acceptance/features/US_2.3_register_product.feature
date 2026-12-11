@module2
Feature: US 2.3 Register new products in the central catalog
  As an Administrador, I want to register new products in the central catalog so that I can
  digitize and centralize the company's offering.

  Scenario: 2.3.1 The form asks for code, description and unit of measure
    Given the Administrador is signed in
    When they open the form to register a product
    Then the form has the mandatory fields "Código *", "Descripción o nombre *" and "Unidad de medida *"

  Scenario: 2.3.2 A missing mandatory field blocks the registration
    Given the Administrador is signed in
    When they open the form to register a product
    And they save it with the code and the description empty
    Then the message "Este campo es obligatorio." is shown
    And the form is still open

  Scenario: 2.3.3 A code that already exists is refused
    Given a product of the catalog
    And the Administrador is signed in
    When they register a product with the same code
    Then the message "El código de producto ya se encuentra registrado en el catálogo" is shown

  Scenario: 2.3.4 A valid product is created "Activo" and can be chosen at once
    Given the Administrador is signed in
    When they register a new product
    Then the catalog lists it as "Activo"
    And a potential customer can find it in the quotation portal

  Scenario: 2.3.5 An Operador cannot register products
    Given the Operador is signed in
    When they open the menu "Catálogo"
    Then there is no "Nuevo producto" button
    And the system refuses that they register a product, with "No tiene permisos para realizar esta acción"
