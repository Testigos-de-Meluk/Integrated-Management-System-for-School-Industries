@module2
Feature: US 2.21 Consult the internal commercial notes of a customer
  As an Operador, I want to consult the internal notes of a customer so that I can review the
  tracking of the relationship.

  Scenario: 2.21.1 The notes are listed newest first
    Given a customer registered with a NIT
    And the customer has the notes "Primera nota sintética" and "Segunda nota sintética"
    And the Operador is signed in
    When they open the profile of the customer
    Then "Segunda nota sintética" is shown before "Primera nota sintética"

  Scenario: 2.21.2 Each note shows its content, date and time, and author
    Given a customer registered with a NIT
    And the customer has the notes "Primera nota sintética" and "Segunda nota sintética"
    And the Operador is signed in
    When they open the profile of the customer
    Then the note "Primera nota sintética" shows its author and date

  Scenario: 2.21.3 An edited note says who edited it and when
    Given a customer registered with a NIT
    And the customer has the notes "Nota original sintética" and "Otra nota sintética"
    And the note "Nota original sintética" was edited to "Nota corregida sintética"
    And the Operador is signed in
    When they open the profile of the customer
    Then the note "Nota corregida sintética" says "editada por"

  Scenario: 2.21.4 Without notes the section says so
    Given a customer registered with a NIT
    And the Operador is signed in
    When they open the profile of the customer
    Then the screen says "Este cliente no tiene notas registradas."

  Scenario: 2.21.5 The notes never go to the customer
    Given a customer registered with a NIT
    And the Operador is signed in
    When they open the profile of the customer
    Then the screen says "nunca se incluyen en PDF ni en correos al cliente"
