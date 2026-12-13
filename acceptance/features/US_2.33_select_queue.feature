@module2
Feature: US 2.33 Select several work orders of the queue
  As an Operador, I want to select several work orders of the queue so that I build the batch to
  export to the accounting system.

  Background:
    Given a work order generated from an approved quotation
    And a second work order generated from an approved quotation
    And the Operador is signed in

  Scenario: 2.33.1 Checked work orders join the batch
    When they select both work orders in the queue
    Then the queue says "2 órdenes seleccionadas"

  Scenario: 2.33.2 Unchecking one leaves it out of the batch
    When they select both work orders in the queue
    And they uncheck the second work order
    Then the queue says "1 orden seleccionada"

  Scenario: 2.33.3 An exported work order cannot join a new batch
    Given the work order was exported to Odoo
    When they open the menu "Exportación a Odoo"
    Then the queue does not list the work order
