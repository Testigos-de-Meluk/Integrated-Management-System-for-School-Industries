@module2
Feature: US 2.22 Register an internal commercial note
  As an Operador, I want to register an internal note on a customer's profile so that the ongoing
  relationship is recorded.

  Scenario: 2.22.1 An active customer offers a field to write a note
    Given a customer registered with a NIT
    And the Operador is signed in
    When they open the profile of the customer
    Then the profile offers the field "Agregar nota"

  Scenario: 2.22.2 An empty note is not saved
    Given a customer registered with a NIT
    And the Operador is signed in
    When they open the profile of the customer
    And they add the note ""
    Then the screen says "La nota no puede estar vacía."

  Scenario: 2.22.3 A valid note is saved with its date, time and author
    Given a customer registered with a NIT
    And the Operador is signed in
    When they open the profile of the customer
    And they add the note "Llamar en enero para la dotación"
    Then the note "Llamar en enero para la dotación" shows its author and date

  Scenario: 2.22.4 An inactive customer does not accept notes
    Given a customer registered with a NIT
    And the customer was deactivated
    And the Operador is signed in
    When they open the profile of the customer
    Then the screen says "El cliente está inactivo: su ficha es de solo lectura."
    And the profile does not offer the field "Agregar nota"
