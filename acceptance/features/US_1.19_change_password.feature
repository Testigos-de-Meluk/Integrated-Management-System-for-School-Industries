@module1
Feature: US 1.19 Update the password of a user account
  As an Administrador, I want to update the password of a user account so that I can reset access
  when necessary.

  Background:
    Given an active Operador account
    And the Administrador is signed in
    And they look for the account in "Cuentas y permisos"
    And they open the password of the account

  Scenario: 1.19.1 The password can be entered manually or generated
    Then the form offers to generate the password or enter it manually

  Scenario: 1.19.2 A manual password must meet the policy
    When they choose to enter the password manually with "debil"
    Then the password is marked invalid with the policy "Mínimo 8 caracteres"

  Scenario: 1.19.3 A generated password meets the policy
    When they confirm a generated password
    Then the user can sign in with the password from the email

  Scenario: 1.19.4 The user is told by email
    When they confirm a generated password
    Then the user receives the email "IMSI · Tu contraseña fue actualizada"
