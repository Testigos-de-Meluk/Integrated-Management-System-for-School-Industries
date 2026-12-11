@module2
Feature: US 2.23 Modify an internal note I recorded
  As an Operador, I want to modify a note that I recorded so that I can correct or expand it.

  Scenario: 2.23.1 Only the author can edit a note
    Given a customer registered with a NIT
    And the customer has the notes "Nota del administrador" and "Otra nota sintética"
    And the Operador is signed in
    And the Operador wrote the note "Nota del operador"
    When they open the profile of the customer
    Then the note "Nota del operador" offers "Editar"
    And the note "Nota del administrador" does not offer "Editar"

  Scenario: 2.23.2 An empty note cannot be saved
    Given a customer registered with a NIT
    And the Operador is signed in
    And the Operador wrote the note "Nota del operador"
    When they open the profile of the customer
    And they edit the note "Nota del operador" to ""
    Then the screen says "La nota no puede estar vacía."

  Scenario: 2.23.3 A valid change keeps the author and records who edited it
    Given a customer registered with a NIT
    And the Operador is signed in
    And the Operador wrote the note "Nota del operador"
    When they open the profile of the customer
    And they edit the note "Nota del operador" to "Nota del operador ampliada"
    Then the note "Nota del operador ampliada" says "editada por"
    And the note "Nota del operador ampliada" shows its author and date

  Scenario: 2.23.4 Notes of an inactive customer cannot be edited
    Given a customer registered with a NIT
    And the Operador is signed in
    And the Operador wrote the note "Nota del operador"
    And the customer was deactivated
    When they open the profile of the customer
    Then the note "Nota del operador" does not offer "Editar"
