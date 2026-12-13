@module1
Feature: US 1.18 Modify user account details
  As an Administrador, I want to modify user account details so that I can keep information and
  permissions up to date.

  Background:
    Given an active Operador account
    And the Administrador is signed in
    And they look for the account in "Cuentas y permisos"
    And they open the account to edit it

  Scenario: 1.18.1 The form opens with the current data
    Then the edit form shows the name and position of the account

  Scenario: 1.18.2 Name, position and role can change; the email cannot
    Then the fields "Nombre completo *", "Cargo *" and "Rol *" can be edited
    And the email is shown but cannot be edited

  Scenario: 1.18.3 A mandatory field left empty blocks saving
    When they empty the name and save
    Then the message "Este campo es obligatorio." is shown
    And the form is still open

  Scenario: 1.18.4 Valid changes are saved and confirmed
    When they change the position to "Jefe de bodega" and save
    Then the screen says "Cambios de la cuenta guardados."
    And the row of "{account.email}" shows "Jefe de bodega"

  Scenario: 1.18.5 A new role applies at once
    When they change the role to "Administrador" and save
    Then the account can open the quotations tray

  Scenario: 1.18.6 The email of an account can never change
    Then the system keeps the original email if someone tries to change it
