@module2
Feature: US 2.4 Modify the description and unit of a product
  As an Administrador, I want to modify the description and unit of measure of a product so that the
  catalog stays up to date.

  Background:
    Given a product of the catalog
    And the Administrador is signed in
    And they look for the product in the catalog
    And they open the product to edit it

  Scenario: 2.4.1 The form opens with the current data
    Then the product form shows its code, description and unit

  Scenario: 2.4.2 Description and unit can change; the code cannot
    Then the code cannot be edited
    And the description and the unit can be edited

  Scenario: 2.4.3 The code of a product can never change
    Then the system keeps the original code if someone tries to change it

  Scenario: 2.4.4 A mandatory field left empty blocks saving
    When they empty the description and save
    Then the message "Este campo es obligatorio." is shown
    And the form is still open

  Scenario: 2.4.5 Valid changes update the catalog
    When they change the description to "Silla escolar renovada" and save
    Then the list shows "Silla escolar renovada"

  Scenario: 2.4.6 An Operador cannot edit products
    Given the Operador is signed in
    Then the system refuses that they edit the product, with "No tiene permisos para realizar esta acción"
