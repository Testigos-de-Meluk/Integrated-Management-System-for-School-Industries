@module2
Feature: US 2.17 Modify customer information
  As an Operador, I want to modify customer information so that the contact details stay up to date.

  Background:
    Given a customer registered with a NIT
    And the Operador is signed in
    And they open the profile of the customer
    And they choose "Editar datos"

  Scenario: 2.17.1 The form opens with the current data
    Then the customer form shows its current name and email

  Scenario: 2.17.2 Name, address, phone and email can change; type and NIT are read only
    Then the customer form lets them change the name, address, phone and email
    And the type of customer and the NIT cannot be edited

  Scenario: 2.17.3 The type and the NIT of a customer can never change
    Then the system keeps the original type and NIT if someone tries to change them

  Scenario: 2.17.4 An invalid email blocks saving
    When they write the email "correo-no-valido" and save
    Then the message "Ingrese un correo electrónico válido." is shown

  Scenario: 2.17.5 Valid changes are shown at once in the profile
    When they write the address "Carrera 7 # 40-62" and save
    Then the profile shows "Carrera 7 # 40-62"

  Scenario: 2.17.6 Earlier work orders keep the customer data they recorded
    Given a work order of the customer
    When they write the name "Nombre Cambiado Sintético" and save
    Then the work order still shows the original name of the customer
