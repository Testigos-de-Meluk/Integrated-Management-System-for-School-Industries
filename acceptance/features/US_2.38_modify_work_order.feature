@module2
Feature: US 2.38 Modify an existing work order
  As an Operador, I want to modify a work order so that I correct or update it while its cycle is
  not concluded.

  Background:
    Given a work order generated from an approved quotation
    And the Operador is signed in

  Scenario: 2.38.1 A pending O.T. opens with its current data
    When they open the work order
    Then the work order shows the quantity 40 for its product

  Scenario: 2.38.2 Customer, products, quantities and agreed date can change; the number cannot
    When they open the work order
    Then the customer, the products, the quantities and the agreed date can be edited
    And the number of the work order is not an editable field

  Scenario: 2.38.3 The number of an O.T. can never change
    Then the system keeps the original number if someone tries to change it

  Scenario: 2.38.4 An invalid quantity or removing every product blocks saving
    When they open the work order
    Then the only product cannot be removed
    And with the quantity "0" the changes cannot be saved

  Scenario: 2.38.5 Valid changes are saved
    When they open the work order
    And they change the quantity of the work order to 55 and save
    Then the work order keeps the quantity 55

  Scenario: 2.38.6 The change is recorded in the activity log
    When they open the work order
    And they change the quantity of the work order to 55 and save
    Then the activity log records the modification of the work order

  Scenario: 2.38.7 An exported, reconciled or annulled O.T. cannot be edited
    Given the work order was exported to Odoo
    When they open the work order
    Then the work order offers no option "Guardar cambios"
