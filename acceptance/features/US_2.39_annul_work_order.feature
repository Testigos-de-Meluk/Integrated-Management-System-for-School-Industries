@module2
Feature: US 2.39 Annul a work order stating a reason
  As an Operador, I want to annul a work order stating a reason so that I can void orders that
  should not be produced.

  Background:
    Given a work order generated from an approved quotation

  Scenario: 2.39.1 Annulling asks for a reason
    Given the Operador is signed in
    When they open the work order
    And they choose to annul it
    Then the dialog asks for "Motivo de la anulación"

  Scenario: 2.39.2 Without a reason it cannot be annulled
    Given the Operador is signed in
    When they open the work order
    And they choose to annul it
    And they confirm without a reason
    Then the message "El motivo es obligatorio." is shown

  Scenario: 2.39.3 With a reason it becomes "Anulada" and stays in the history
    Given the Operador is signed in
    When they open the work order
    And they annul it with the reason "El colegio canceló el pedido"
    Then the work order shows the status "Anulada"

  Scenario: 2.39.4 The annulment is recorded with its reason
    Given the Operador is signed in
    When they open the work order
    And they annul it with the reason "El colegio canceló el pedido"
    Then the activity log records the annulment with the reason "El colegio canceló el pedido"

  Scenario: 2.39.5 An annulled work order cannot be annulled again
    Given the work order was annulled
    And the Operador is signed in
    When they open the work order
    Then the work order offers no option "Anular"

  Scenario: 2.39.6 After the export, annulling warns to annul it in Odoo too
    Given the work order was exported to Odoo
    And the Operador is signed in
    When they open the work order
    And they choose to annul it
    Then the dialog warns that it must also be annulled in Odoo
