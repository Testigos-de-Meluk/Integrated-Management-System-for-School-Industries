@module1
Feature: US 1.3 Enter the 6-digit code of the authenticator app
  As a system user, I want to enter the 6-digit temporary code from my authenticator app after my
  password so that only I can enter with my account.

  Background:
    Given an active Operador account
    And the account has already linked its authenticator app
    And they entered their email address and password

  Scenario: 1.3.1 The right code lets the person in
    When they enter the current code of their authenticator app
    Then they are inside the platform

  Scenario: 1.3.2 A wrong code is refused
    When they enter a wrong code
    Then the message "Código de verificación incorrecto o expirado" is shown

  Scenario: 1.3.3 A code that is not 6 digits is refused without spending an attempt
    When they enter "12a4" as the code
    Then the message "El código debe contener 6 dígitos." is shown
    And the code field only kept the digits "124"

  Scenario: 1.3.4 Without the code no screen can be opened
    When they open "/clientes" before entering the code
    Then the login screen is shown

  Scenario: 1.3.5 Wrong codes count for the temporary lock
    When they enter a wrong code 3 times
    Then the message "Cuenta bloqueada temporalmente" is shown
