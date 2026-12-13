@module1
Feature: US 1.5 Only one active session per account
  As a system user, I want my account to keep only one active session at a time so that nobody can
  use my credentials at the same time without my knowing.

  Scenario: 1.5.1 A new login closes the previous session
    Given the Operador is signed in
    When the same account signs in on another computer
    And the first computer opens the menu "Clientes"
    Then the login screen is shown

  Scenario: 1.5.2 The first computer is told why its session closed
    Given the Operador is signed in
    When the same account signs in on another computer
    And the first computer opens the menu "Clientes"
    Then the message "Su sesión ha sido cerrada debido a un nuevo inicio de sesión en otro dispositivo" is shown

  Scenario: 1.5.3 The tokens of the closed session stop working
    Given an active Operador account
    Then after a second login the tokens of the first session are refused
