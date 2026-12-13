@module2
Feature: US 2.40 Update the status of a work order following its workflow
  As an Operador, I want to update the status of a work order following its workflow so that its
  progress is always known.

  Background:
    Given a work order generated from an approved quotation

  Scenario: 2.40.1 "Registrada en Odoo" only comes from the export
    Given the Operador is signed in
    When they open the work order
    Then the work order offers no option to mark it "Registrada en Odoo"

  Scenario: 2.40.2 From "Registrada en Odoo" it can only be reconciled or annulled
    Given the work order was exported to Odoo
    And the Operador is signed in
    When they open the work order
    Then the work order offers "Marcar como Conciliada" and "Anular"

  Scenario: 2.40.3 It cannot jump from "Pendiente" to "Conciliada"
    Given the Operador is signed in
    When they open the work order
    Then the work order offers no option "Marcar como Conciliada"
    And the system refuses to reconcile a pending work order

  Scenario: 2.40.4 A reconciled work order can only be annulled
    Given the work order was exported to Odoo
    And the work order was reconciled
    And the Operador is signed in
    When they open the work order
    Then the work order offers no option "Marcar como Conciliada"
    And the work order offers "Anular" with the warning to annul it in Odoo too

  Scenario: 2.40.4 An annulled work order cannot change any more
    Given the work order was annulled
    And the Operador is signed in
    When they open the work order
    Then the work order offers no option "Anular"
    And the work order offers no option "Marcar como Conciliada"

  Scenario: 2.40.5 The change of status is recorded in the activity log
    Given the work order was exported to Odoo
    And the Operador is signed in
    When they open the work order
    And they reconcile it with today's dispatch date
    Then the activity log records the change of status of the work order

  Scenario: 2.40.6 Reconciling requires the real dispatch date, never in the future
    Given the work order was exported to Odoo
    And the Operador is signed in
    When they open the work order
    And they try to reconcile it with tomorrow's date
    Then the reconciliation is refused
    And the work order shows the status "Registrada en Odoo"
