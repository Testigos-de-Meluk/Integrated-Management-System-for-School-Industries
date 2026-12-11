@module2
Feature: US 2.24 Delete an internal note
  As an Operador, I want to delete an internal note so that information no longer valid is removed.

  Background:
    Given a customer registered with a NIT
    And the customer has the notes "Nota para borrar" and "Otra nota sintética"

  Scenario: 2.24.1 Deleting any note, whoever wrote it, asks for confirmation
    Given the Operador is signed in
    When they open the profile of the customer
    And they choose to delete the note "Nota para borrar"
    Then a dialog asks "¿Eliminar esta nota"

  Scenario: 2.24.2 Confirming removes the note
    Given the Operador is signed in
    When they open the profile of the customer
    And they delete the note "Nota para borrar"
    Then the profile does not show "Nota para borrar"

  Scenario: 2.24.3 Cancelling keeps the note
    Given the Operador is signed in
    When they open the profile of the customer
    And they choose to delete the note "Nota para borrar"
    And they cancel the dialog
    Then the profile shows "Nota para borrar"

  Scenario: 2.24.4 The deletion is recorded with the content of the note
    Given the Operador is signed in
    When they open the profile of the customer
    And they delete the note "Nota para borrar"
    Then the activity log records the deletion with the text "Nota para borrar"

  Scenario: 2.24.5 Notes of an inactive customer cannot be deleted
    Given the customer was deactivated
    And the Operador is signed in
    When they open the profile of the customer
    Then the note "Nota para borrar" does not offer "Eliminar"
