@module2
Feature: US 2.18 Deactivate customers without deleting them
  As an Operador, I want to deactivate customers without deleting them so that I can prevent
  their use in new operations without losing their history.

  Background:
    Given a customer registered with a NIT

  Scenario: 2.18.1 An active customer can be deactivated
    Given the Operador is signed in
    When they open the profile of the customer
    Then the profile has the option "Desactivar cliente"

  Scenario: 2.18.2 Deactivating changes the status to "Inactivo" and keeps the record
    Given the Operador is signed in
    When they open the profile of the customer
    And they deactivate the customer
    Then the profile shows the status "Inactivo"

  Scenario: 2.18.3 An inactive customer cannot be chosen for a new work order
    Given an approved quotation without a customer
    And the customer was deactivated
    And the Operador is signed in
    When they start a work order for that quotation and look for the customer
    Then the customer cannot be chosen

  Scenario: 2.18.4 The profile of an inactive customer is read-only
    Given the customer was deactivated
    And the Operador is signed in
    When they open the profile of the customer
    Then the profile has no option "Editar datos"
    And the screen says "solo lectura"

  Scenario: 2.18.5 There is no option to delete a customer
    Given the Operador is signed in
    When they open the profile of the customer
    Then the profile has no option to delete the customer

  Scenario: 2.18.6 A reactivated customer is available again
    Given the customer was deactivated
    And the Operador is signed in
    When they open the profile of the customer
    And they reactivate the customer
    Then the profile shows the status "Activo"
    And the activity log records the reactivation of the customer
