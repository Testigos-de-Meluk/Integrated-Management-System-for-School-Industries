@module2
Feature: US 2.28 Modify a preliminary quotation
  As an Administrador, I want to modify a preliminary quotation so that I can adjust its commercial
  conditions before approving it.

  Background:
    Given a quotation requested in the portal

  Scenario: 2.28.1 A quotation under review can be modified
    Given the Administrador is signed in
    When they open the quotation
    Then the quantities and final prices can be edited

  Scenario: 2.28.2 Quantities, products, prices, conditions and dispatch date can be adjusted
    Given the Administrador is signed in
    When they open the quotation
    Then the quantities and final prices can be edited
    And products can be added from the catalog and removed
    And the dispatch date and the commercial conditions can be edited

  Scenario: 2.28.3 A modified price applies only to that quotation
    Given a second quotation requested with the same product
    And the Administrador is signed in
    When they open the quotation
    And they change the quantity to 55 and save the changes with a reason
    Then the second quotation keeps its own quantity

  Scenario: 2.28.4 Only active catalog products can be added
    Given an inactive product of the catalog
    And the Administrador is signed in
    When they open the quotation
    And they look for the inactive product to add it
    Then the inactive product is not offered

  Scenario: 2.28.5 An invalid quantity blocks saving
    Given the Administrador is signed in
    When they open the quotation
    And they change the quantity to 0
    Then the message "Cada cantidad debe ser un número entero mayor que cero." is shown
    And the changes cannot be saved

  Scenario: 2.28.6 Saving recalculates the total and leaves it "Modificada"
    Given the Administrador is signed in
    When they open the quotation
    And they change the quantity to 55 and save the changes with a reason
    Then the quotation shows the status "Modificada"
    And the quantity shown is 55

  Scenario: 2.28.7 The modification is recorded with its detail
    Given the Administrador is signed in
    When they open the quotation
    And they change the quantity to 55 and save the changes with a reason
    Then the activity log records the modification with its reason

  Scenario: 2.28.8 An approved quotation cannot be modified
    Given the quotation was approved
    And the Administrador is signed in
    When they open the quotation
    Then it offers no option to modify, approve or reject it

  Scenario: 2.28.9 An Operador cannot modify quotations
    Given the Operador is signed in
    Then the system refuses that they modify the quotation, with "No tiene permisos para realizar esta acción"

  Scenario: 2.28.10 A modification requires a reason
    Given the Administrador is signed in
    When they open the quotation
    And they change the quantity to 55 and try to save without a reason
    Then the message "El motivo es obligatorio." is shown
