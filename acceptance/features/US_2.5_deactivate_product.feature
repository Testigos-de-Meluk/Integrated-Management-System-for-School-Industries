@module2
Feature: US 2.5 Deactivate products without deleting them
  As an Administrador, I want to deactivate products without deleting them so that I can remove
  them from new quotations without losing their history.

  Background:
    Given a product of the catalog
    And a quotation requested with that product

  Scenario: 2.5.1 An active product can be deactivated
    Given the Administrador is signed in
    When they look for the product in the catalog
    Then the product has the option "Desactivar"

  Scenario: 2.5.2 Deactivating changes the status to "Inactivo" and keeps the record
    Given the Administrador is signed in
    When they look for the product in the catalog
    And they deactivate it
    Then the catalog lists it as "Inactivo"

  Scenario: 2.5.3 An inactive product is not offered in new quotations
    Given the product was deactivated
    Then a potential customer cannot find it in the quotation portal

  Scenario: 2.5.4 An inactive product stays visible in earlier quotations
    Given the product was deactivated
    And the Administrador is signed in
    When they open the earlier quotation
    Then the quotation still shows the product

  Scenario: 2.5.5 There is no option to delete a product
    Given the Administrador is signed in
    When they look for the product in the catalog
    Then the product has no option to delete it

  Scenario: 2.5.6 An Operador cannot deactivate products
    Given the Operador is signed in
    Then the system refuses that they deactivate the product, with "No tiene permisos para realizar esta acción"
